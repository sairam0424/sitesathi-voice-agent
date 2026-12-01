"""The seam between this project and a live model session.

`LiveArm` is the one interface the server and the evaluation harness use. `AdkArm`
implements it with Google's ADK `Runner.run_live` and a `LiveRequestQueue`.
"""

import asyncio
import contextlib
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from google.adk.agents.live_request_queue import LiveRequestQueue
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import errors as genai_errors
from google.genai import types
from websockets.exceptions import WebSocketException

from gva.costs import usage_to_rec
from gva.live.runconfig import LiveSettings, build_run_config

# Failures a live session can end with. Anything else is a bug and should crash loudly.
UPSTREAM_ERRORS = (
    RuntimeError,
    OSError,
    ValueError,
    genai_errors.APIError,
    WebSocketException,
)

APP_NAME = "gva"
USER_ID = "tech"
AUDIO_IN_MIME = "audio/pcm;rate=16000"

Kind = Literal[
    "audio",
    "input_transcript",
    "output_transcript",
    "interrupted",
    "turn_complete",
    "tool_call",
    "tool_result",
    "usage",
    "error",
]


@dataclass(frozen=True)
class BridgeEvent:
    """One thing the model side did. `t` is time.monotonic() when it was seen.

    data: audio bytes (24 kHz PCM) | {text, finished} for transcripts | None for
    interrupted and turn_complete | {id, name, args} | {id, name, result} |
    a UsageRec | {code, message} for errors.
    """

    kind: Kind
    t: float
    data: Any = None


class LiveArm(Protocol):
    async def start(self, session_id: str) -> None: ...
    async def send_pcm(self, chunk: bytes) -> None: ...
    async def mark_user_speech_start(self) -> None: ...
    async def mark_user_turn_end(self, speech_end_offset_ms: int = 0) -> None: ...
    async def activity_start(self) -> None: ...
    async def activity_end(self) -> None: ...
    def events(self) -> AsyncIterator[BridgeEvent]: ...
    async def close(self) -> None: ...


def default_runner_factory(agent: Any) -> Runner:
    return Runner(
        app_name=APP_NAME,
        agent=agent,
        session_service=InMemorySessionService(),
        auto_create_session=True,
    )


def _function_parts(event: Any, attribute: str) -> list[Any]:
    parts = getattr(getattr(event, "content", None), "parts", None) or []
    return [
        getattr(p, attribute) for p in parts if getattr(p, attribute, None) is not None
    ]


def map_event(event: Any, turns_done: int) -> list[BridgeEvent]:
    """Translate one ADK event into bridge events, in a stable order.

    turn_complete is emitted last so everything that arrived with it comes first.
    """
    now = time.monotonic()
    out: list[BridgeEvent] = []

    for part in getattr(getattr(event, "content", None), "parts", None) or []:
        blob = getattr(part, "inline_data", None)
        if (
            blob is not None
            and (blob.mime_type or "").startswith("audio/")
            and blob.data
        ):
            out.append(BridgeEvent("audio", now, bytes(blob.data)))

    for kind, field in (
        ("input_transcript", "input_transcription"),
        ("output_transcript", "output_transcription"),
    ):
        transcript = getattr(event, field, None)
        if transcript is not None and transcript.text is not None:
            out.append(
                BridgeEvent(
                    kind,
                    now,
                    {"text": transcript.text, "finished": bool(transcript.finished)},
                )
            )

    for call in _function_parts(event, "function_call"):
        out.append(
            BridgeEvent(
                "tool_call",
                now,
                {"id": call.id, "name": call.name, "args": dict(call.args or {})},
            )
        )
    for reply in _function_parts(event, "function_response"):
        out.append(
            BridgeEvent(
                "tool_result",
                now,
                {"id": reply.id, "name": reply.name, "result": reply.response},
            )
        )

    if getattr(event, "usage_metadata", None) is not None:
        out.append(
            BridgeEvent("usage", now, usage_to_rec(event.usage_metadata, turns_done))
        )
    if getattr(event, "error_code", None) or getattr(event, "error_message", None):
        message = str(event.error_message or event.error_code)
        out.append(
            BridgeEvent("error", now, {"code": "upstream_error", "message": message})
        )
    if getattr(event, "interrupted", None):
        out.append(BridgeEvent("interrupted", now))
    if getattr(event, "turn_complete", None):
        out.append(BridgeEvent("turn_complete", now))
    return out


class AdkArm:
    """A LiveArm backed by ADK's run_live. One arm serves one session."""

    def __init__(
        self,
        agent: Any,
        settings: LiveSettings,
        runner_factory: Callable[[Any], Any] | None = None,
    ) -> None:
        self._agent = agent
        self._settings = settings
        self._runner_factory = runner_factory or default_runner_factory
        self._queue: LiveRequestQueue | None = None
        self._task: asyncio.Task | None = None
        self._out: asyncio.Queue[BridgeEvent | None] = asyncio.Queue()
        self._turns_done = 0
        self._ended = False

    @property
    def queue_closed(self) -> bool:
        return self._queue is not None and self._queue.closed

    async def start(self, session_id: str) -> None:
        if self._task is not None:
            raise RuntimeError("an arm serves one session")
        self._queue = LiveRequestQueue()
        runner = self._runner_factory(self._agent)
        self._task = asyncio.create_task(self._pump(runner, session_id))
        await asyncio.sleep(
            0
        )  # let the run begin, so a session exists when start returns

    async def _pump(self, runner: Any, session_id: str) -> None:
        try:
            stream = runner.run_live(
                user_id=USER_ID,
                session_id=session_id,
                live_request_queue=self._queue,
                run_config=build_run_config(self._settings),
            )
            async for event in stream:
                for bridged in map_event(event, self._turns_done):
                    if bridged.kind == "turn_complete":
                        self._turns_done += 1
                    await self._out.put(bridged)
        except asyncio.CancelledError:
            raise
        except (
            UPSTREAM_ERRORS
        ) as exc:  # report upstream failures to the caller as an event
            await self._out.put(
                BridgeEvent(
                    "error",
                    time.monotonic(),
                    {"code": "upstream_error", "message": str(exc)},
                )
            )
        finally:
            if self._queue is not None:
                self._queue.close()
            self._finish_stream()

    def _finish_stream(self) -> None:
        if not self._ended:
            self._ended = True
            self._out.put_nowait(None)

    def _require_queue(self) -> LiveRequestQueue:
        if self._queue is None:
            raise RuntimeError("arm not started")
        return self._queue

    async def send_pcm(self, chunk: bytes) -> None:
        self._require_queue().send_realtime(
            types.Blob(data=chunk, mime_type=AUDIO_IN_MIME)
        )

    async def mark_user_speech_start(self) -> None:
        """Nothing to tell the model: its own voice detection hears the speech."""

    async def mark_user_turn_end(self, speech_end_offset_ms: int = 0) -> None:
        """Nothing to tell the model; the server feeds the guard from client frames."""

    async def activity_start(self) -> None:
        self._require_queue().send_activity_start()

    async def activity_end(self) -> None:
        self._require_queue().send_activity_end()

    async def events(self) -> AsyncIterator[BridgeEvent]:
        while True:
            item = await self._out.get()
            if item is None:
                self._out.put_nowait(None)  # keep later iterations from hanging
                return
            yield item

    async def close(self) -> None:
        if self._queue is not None:
            self._queue.close()
        if self._task is not None and not self._task.done():
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        self._finish_stream()


async def warm_up(
    agent: Any,
    settings: LiveSettings,
    runner_factory: Callable[[Any], Any] | None = None,
    settle_s: float = 2.0,
) -> None:
    """Open and close one throwaway session so ADK's lazy imports and the first
    connection happen before any timing starts.

    Without it the first session of a process pays a stall of up to several seconds
    inside the event loop (measured: heavy imports as the session opens), which delays
    the audio clock and inflates the first latency figure. Sends no audio, so it costs
    nothing. Upstream failures are ignored here; the real session reports them.
    """
    arm = AdkArm(agent, settings, runner_factory=runner_factory)
    try:
        await arm.start("warm-up-" + str(time.monotonic_ns()))
        await asyncio.sleep(settle_s)
    except UPSTREAM_ERRORS:
        pass
    finally:
        await arm.close()
