"""Run one scored trial against a live arm and describe what happened.

A trial streams one clip, watches the model's events, optionally sends a follow-up
("yes" after the read-back) or an interruption on a trigger, then reads the database
before and after to score the outcome from state, not from what was said.
"""

import asyncio
import hashlib
import json
import time
import uuid
import wave
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from evals.paced_sender import SendResult, send_wav
from evals.scoring import Expected, ToolCallRec, score_trial
from gva import config
from gva.costs import UsageRec
from gva.live.bridge import UPSTREAM_ERRORS
from gva.live.runconfig import LiveSettings

Outcome = Literal["ok", "silent", "phantom", "rate_limited", "error"]
RATE_LIMIT_MARKERS = ("429", "resource_exhausted", "quota")
OUTPUT_BYTES_PER_MS = 48  # 24 kHz, 16-bit, mono
TRACED_KINDS = ("audio", "tool_call", "tool_result", "interrupted", "turn_complete")
TURN_ACTIVITY = ("audio", "tool_call", "interrupted")


@dataclass(frozen=True)
class FollowUp:
    """Send `clip` after the first turn_complete that follows `after_tool`'s result with
    audio in between (the guard's read-back condition), waiting at most `wait_s`.
    If the next commit result has status `resend_on_status`, send it once more."""

    clip: str
    after_tool: str
    wait_s: float = 20.0
    resend_on_status: str | None = None


@dataclass(frozen=True)
class InterruptSpec:
    """Send `clip` `delay_ms` after the first model audio or after a tool call."""

    clip: str
    trigger: Literal["first_audio", "tool_call"]
    tool: str | None
    delay_ms: int


@dataclass(frozen=True)
class TrialSpec:
    row: str
    utt_id: str
    clip: str
    speech_start_ms: int = 0
    speech_end_ms: int = 0
    set: str = "synthetic"
    cond: str = "clean"
    variant: str = "V1"
    lang: str = ""
    rep: int = 0
    clip_kind: Literal["speech", "noise"] = "speech"
    ptt: bool = False
    expected: Expected | None = None
    snapshot: Callable[[], dict] | None = None
    follow: FollowUp | None = None
    followup_kind: Literal["yes", "no"] | None = None
    interrupt: InterruptSpec | None = None
    fingerprint: str = ""
    arm_name: Literal["adk", "ws"] = "adk"


@dataclass(frozen=True)
class TrialResult:
    row: str
    utt_id: str
    arm: str
    set: str
    cond: str
    variant: str
    lang: str
    rep: int
    followup: str | None
    fingerprint: str
    outcome: Outcome
    eos_to_first_audio_ms: float | None
    answer_after_tool_ms: float | None
    onset_to_interrupted_ms: float | None
    setup_ms: float | None
    duration_s: float
    pacing_ok: bool
    setup_failed: bool
    attempts: int
    tool_calls: list[ToolCallRec]
    commit_results: list[str]
    interrupted: bool
    close_code: int | None
    usage: list[UsageRec]
    score: dict | None
    before: dict | None
    after: dict | None
    metrics: dict = field(default_factory=dict)


def result_to_dict(result: TrialResult) -> dict:
    return asdict(result)


def fingerprint(
    settings: LiveSettings,
    instruction: str,
    tool_names: Sequence[str],
    parameter_names: Mapping[str, Sequence[str]],
) -> str:
    """A hash of everything that defines the configuration under test."""
    payload = {
        "model": config.LIVE_MODEL,
        "instruction": instruction,
        "tools": sorted(tool_names),
        "parameters": {
            name: list(params) for name, params in sorted(parameter_names.items())
        },
        "language_code": settings.language_code,
        "vad_tuned": settings.vad_tuned,
        "push_to_talk": settings.push_to_talk,
        "search_behavior": settings.search_behavior,
        "compression": [config.COMPRESSION_TRIGGER, config.COMPRESSION_TARGET],
        "resumption": True,
        "frame_samples": config.FRAME_SAMPLES,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def compute_eos_to_first_audio_ms(
    first_audio_t: float, stream_start: float, speech_end_ms: int
) -> float:
    """Time from the scheduled end of the technician's speech to the first model audio."""
    return (first_audio_t - (stream_start + speech_end_ms / 1000)) * 1000


def _is_rate_limited(message: str) -> bool:
    lowered = message.lower()
    return any(marker in lowered for marker in RATE_LIMIT_MARKERS)


def _clip_ms(path: str) -> int:
    with wave.open(path, "rb") as handle:
        return round(handle.getnframes() / handle.getframerate() * 1000)


@dataclass
class _Obs:
    """What one attempt saw. Internal to this module and mutated only by _Attempt."""

    tool_calls: list[ToolCallRec] = field(default_factory=list)
    commit_results: list[str] = field(default_factory=list)
    search_hits: list[str] = field(default_factory=list)
    usage: list[UsageRec] = field(default_factory=list)
    first_event_t: float | None = None
    first_audio_t: float | None = None
    last_audio_t: float | None = None
    last_audio_before_interrupted_t: float | None = None
    last_tool_result_t: float | None = None
    answer_after_tool_ms: float | None = None
    model_activity: bool = False
    interrupted: bool = False
    interrupt_onset_t: float | None = None
    onset_to_interrupted_ms: float | None = None
    followup_sent: bool = False
    interrupt_sent: bool = False
    error: dict | None = None
    sender: SendResult | None = None
    stream_start: float | None = None
    before: dict | None = None
    after: dict | None = None
    duration_s: float = 0.0
    began: float = 0.0
    pending_tools: int = 0
    audio_ms_while_tool_pending: float = 0.0
    late_tool_results: int = 0
    trace: list = field(default_factory=list)
    heard: list = field(default_factory=list)  # (text, finished) of the input transcript
    said: list = field(default_factory=list)  # the same for the model's own speech


_WAKE = object()  # queued to make the loop recompute its timers
TRANSCRIPT_LIMIT = 600


def _spoken_text(segments: list) -> str:
    """The final transcript segments, or the joined fragments if none was marked final."""
    finals = [text for text, finished in segments if finished]
    joined = " ".join(t.strip() for t in finals) if finals else "".join(text for text, _ in segments)
    return joined.strip()[:TRANSCRIPT_LIMIT]


async def _pump(arm: Any, out: asyncio.Queue) -> None:
    try:
        async for event in arm.events():
            await out.put(event)
    finally:
        await out.put(None)


class _Attempt:
    """One try at a trial: stream, watch, trigger follow-ups, then read the state."""

    def __init__(
        self,
        arm: Any,
        spec: TrialSpec,
        quiet_s: float,
        silent_s: float,
        hard_cap_s: float,
    ) -> None:
        self.arm, self.spec = arm, spec
        self.quiet_s, self.silent_s, self.hard_cap_s = quiet_s, silent_s, hard_cap_s
        self.obs = _Obs()
        self.tasks: list[asyncio.Task] = []
        self.follow_state = "waiting" if spec.follow else "none"
        self.saw_audio_since_tool = False
        self.resent = False
        self.quiet_deadline: float | None = None
        self.quiet_armed = False  # a turn has completed, so silence can now end the trial
        self.model_events = 0
        self.interrupt_triggered = False

    def _launch(self, coro: Any) -> asyncio.Task:
        task = asyncio.create_task(coro)
        self.tasks.append(task)
        return task

    async def _send_clip(self) -> None:
        """Stream the trial's own clip. The stream start is noted before the first
        chunk so timing does not depend on the clip finishing (it ends in silence)."""
        spec = self.spec
        self.obs.stream_start = time.monotonic()
        self.obs.sender = await send_wav(
            self.arm,
            spec.clip,
            spec.speech_end_ms,
            speech_start_ms=spec.speech_start_ms,
            ptt=spec.ptt,
        )

    async def _send_follow_up(self) -> None:
        self.obs.followup_sent = True
        clip = self.spec.follow.clip
        seen = self.model_events
        await send_wav(self.arm, clip, _clip_ms(clip))  # the default 1.5 s of silence
        if self.model_events == seen:  # the model did nothing at all: give up after the window
            self.quiet_armed = True
            self.quiet_deadline = time.monotonic() + self.silent_s
            self.out.put_nowait(_WAKE)

    async def _send_interrupt(self) -> None:
        interrupt = self.spec.interrupt
        await asyncio.sleep(interrupt.delay_ms / 1000)
        self.obs.interrupt_sent = True
        self.obs.interrupt_onset_t = time.monotonic()
        await send_wav(self.arm, interrupt.clip, _clip_ms(interrupt.clip))

    def _maybe_interrupt(self, trigger: str, tool: str | None = None) -> None:
        interrupt = self.spec.interrupt
        if (
            interrupt is None
            or self.interrupt_triggered
            or interrupt.trigger != trigger
        ):
            return
        if trigger == "tool_call" and interrupt.tool != tool:
            return
        self.interrupt_triggered = True
        self._launch(self._send_interrupt())

    def _trace(self, event: Any) -> None:
        """Append [kind, ms since the attempt began, label] for the events that matter;
        a run of audio chunks is one entry whose label counts the chunks."""
        if event.kind not in TRACED_KINDS:
            return
        trace = self.obs.trace
        if event.kind == "audio" and trace and trace[-1][0] == "audio":
            trace[-1][2] += 1
            return
        if event.kind == "audio":
            label = 1
        elif event.kind in ("tool_call", "tool_result"):
            label = event.data["name"]
        else:
            label = None
        trace.append([event.kind, round((event.t - self.obs.began) * 1000), label])

    def _refresh_quiet(self, now: float) -> None:
        """Once a turn has completed, silence for `quiet_s` ends the trial, counted from the
        latest event of any kind (a usage report or a late tool result trailing the last
        turn_complete must not hold it open). While a tool is still pending it cannot end."""
        if self.quiet_armed and self.obs.pending_tools == 0:
            self.quiet_deadline = now + self.quiet_s
        else:
            self.quiet_deadline = None

    def _on_event(self, event: Any, now: float) -> bool:
        """Update observations from one bridge event. Returns True to stop (error)."""
        obs = self.obs
        if obs.first_event_t is None and event.kind != "error":
            obs.first_event_t = now
        if event.kind == "error":
            obs.error = event.data
            return True
        self._trace(event)
        self.model_events += 1
        if event.kind in TURN_ACTIVITY:
            # A turn is under way. This API sends turn_complete several seconds after the audio
            # burst, so only that turn_complete (not silence) may end the wait. Bookkeeping events
            # (usage, a late tool result, transcripts) leave the timer as it was.
            self.quiet_armed = False

        if event.kind == "audio":
            obs.model_activity = True
            self.saw_audio_since_tool = True
            if obs.first_audio_t is None:
                obs.first_audio_t = event.t
            obs.last_audio_t = event.t
            if obs.pending_tools > 0:
                obs.audio_ms_while_tool_pending += len(event.data) / OUTPUT_BYTES_PER_MS
            if obs.last_tool_result_t is not None and obs.answer_after_tool_ms is None:
                obs.answer_after_tool_ms = (event.t - obs.last_tool_result_t) * 1000
            self._maybe_interrupt("first_audio")
        elif event.kind == "tool_call":
            obs.model_activity = True
            obs.pending_tools += 1
            obs.tool_calls.append(
                ToolCallRec(event.data["name"], event.data["args"], event.t)
            )
            self._maybe_interrupt("tool_call", event.data["name"])
        elif event.kind == "tool_result":
            self._on_tool_result(event)
        elif event.kind == "usage":
            obs.usage.append(event.data)
        elif event.kind == "input_transcript":
            obs.heard.append((event.data["text"], event.data["finished"]))
        elif event.kind == "output_transcript":
            obs.said.append((event.data["text"], event.data["finished"]))
        elif event.kind == "interrupted":
            if (
                not obs.interrupted
            ):  # audio after this belongs to the reply, not the old answer
                obs.last_audio_before_interrupted_t = obs.last_audio_t
            obs.interrupted = True
            if (
                obs.interrupt_onset_t is not None
                and obs.onset_to_interrupted_ms is None
            ):
                obs.onset_to_interrupted_ms = (event.t - obs.interrupt_onset_t) * 1000
        elif event.kind == "turn_complete":
            obs.model_activity = True
            self._on_turn_complete(now)
        self._refresh_quiet(now)
        return False

    def _on_tool_result(self, event: Any) -> None:
        obs, follow = self.obs, self.spec.follow
        name, result = event.data["name"], event.data["result"] or {}
        obs.pending_tools = max(0, obs.pending_tools - 1)
        if obs.interrupt_onset_t is not None and event.t > obs.interrupt_onset_t:
            obs.late_tool_results += (
                1  # the call was still running when the user interrupted
            )
        obs.last_tool_result_t = event.t
        obs.answer_after_tool_ms = None
        self.saw_audio_since_tool = False
        if name == "search_knowledge":
            obs.search_hits += [
                h["cite"] for h in result.get("hits", []) if "cite" in h
            ]
        if "commit" in name:
            status = result.get("status")
            obs.commit_results.append(status)
            if (
                follow
                and follow.resend_on_status == status
                and self.follow_state == "sent"
                and not self.resent
            ):
                self.resent = True
                self.follow_state = "armed"
        if follow and name == follow.after_tool and self.follow_state == "waiting":
            self.follow_state = "armed"

    def _on_turn_complete(self, now: float) -> None:
        if self.follow_state == "armed" and self.saw_audio_since_tool:
            self.follow_state = "sent"
            self._launch(self._send_follow_up())
        elif self.follow_state not in ("waiting", "armed"):
            self.quiet_armed = True

    async def run(self) -> None:
        obs, spec = self.obs, self.spec
        out: asyncio.Queue = asyncio.Queue()
        self.out = out  # a follow-up send puts a wake-up marker here after moving the deadline
        obs.before = spec.snapshot() if spec.snapshot else None
        obs.began = began = time.monotonic()
        await self.arm.start("t-" + uuid.uuid4().hex[:16])
        pump = self._launch(_pump(self.arm, out))
        self._launch(self._send_clip())
        speech_end = began + spec.speech_end_ms / 1000
        cap = began + self.hard_cap_s
        response_by = speech_end + self.silent_s
        follow_gives_up = speech_end + (spec.follow.wait_s if spec.follow else 0.0)

        try:
            while True:
                limits = [cap]
                if not obs.model_activity:
                    limits.append(response_by)
                if self.follow_state == "waiting":
                    limits.append(follow_gives_up)
                if self.quiet_deadline is not None:
                    limits.append(self.quiet_deadline)
                try:
                    event = await asyncio.wait_for(
                        out.get(), timeout=max(0.0, min(limits) - time.monotonic())
                    )
                except TimeoutError:
                    now = time.monotonic()
                    if now >= cap:
                        break
                    if self.follow_state == "waiting" and now >= follow_gives_up:
                        self.follow_state = "abandoned"
                    if (
                        self.quiet_deadline is not None
                        and now >= self.quiet_deadline
                        and self.follow_state in ("none", "abandoned", "sent")
                    ):
                        break
                    if not obs.model_activity and now >= response_by:
                        break
                    continue
                if event is _WAKE:
                    continue  # only the timers changed: recompute the wait
                if event is None or self._on_event(event, time.monotonic()):
                    break
        finally:
            obs.duration_s = time.monotonic() - began
            pump.cancel()

    async def finish(self, settle_s: float) -> None:
        obs = self.obs
        if self.spec.snapshot:
            await asyncio.sleep(settle_s)
            obs.after = self.spec.snapshot()
        await self.arm.close()
        for task in self.tasks:
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)


def _settle_seconds() -> float:
    return (config.COMMIT_GRACE_MS + 500) / 1000


async def _one_attempt(
    arm_factory: Callable[[], Any], spec: TrialSpec, **limits: float
) -> _Attempt:
    arm = arm_factory()
    attempt = _Attempt(
        arm, spec, limits["quiet_s"], limits["silent_s"], limits["hard_cap_s"]
    )
    try:
        await attempt.run()
    except UPSTREAM_ERRORS as exc:  # a failure to start or stream is an upstream error
        attempt.obs.error = {"code": "upstream_error", "message": str(exc)}
    finally:
        await attempt.finish(limits["settle_s"])
    return attempt


def _outcome(spec: TrialSpec, obs: _Obs) -> Outcome:
    if obs.error:
        return (
            "rate_limited"
            if _is_rate_limited(str(obs.error.get("message", "")))
            else "error"
        )
    if spec.clip_kind == "noise":
        return "phantom" if obs.model_activity else "ok"
    return "ok" if obs.model_activity else "silent"


async def run_trial(
    arm_factory: Callable[[], Any],
    spec: TrialSpec,
    *,
    quiet_s: float = 3.0,
    silent_s: float = 8.0,
    hard_cap_s: float = 60.0,
    backoff_s: float = 5.0,
    max_retries: int = 3,
    settle_s: float | None = None,
) -> TrialResult:
    """Run a trial, retrying rate-limited attempts (a retried trial counts once).

    `arm_factory` builds a fresh arm per attempt because an arm serves one session.
    """
    limits = {
        "quiet_s": quiet_s,
        "silent_s": silent_s,
        "hard_cap_s": hard_cap_s,
        "settle_s": _settle_seconds() if settle_s is None else settle_s,
    }
    attempts = 0
    while True:
        attempts += 1
        attempt = await _one_attempt(arm_factory, spec, **limits)
        obs = attempt.obs
        rate_limited = obs.error is not None and _is_rate_limited(
            str(obs.error.get("message", ""))
        )
        if rate_limited and attempts <= max_retries:
            await asyncio.sleep(backoff_s)
            continue
        break

    sender = obs.sender
    first_audio = obs.first_audio_t
    score = None
    if spec.expected is not None and obs.before is not None and obs.after is not None:
        score = asdict(
            score_trial(
                spec.expected, obs.tool_calls, obs.before, obs.after, obs.search_hits
            )
        )
    return TrialResult(
        row=spec.row,
        utt_id=spec.utt_id,
        arm=spec.arm_name,
        set=spec.set,
        cond=spec.cond,
        variant=spec.variant,
        lang=spec.lang,
        rep=spec.rep,
        followup=spec.followup_kind,
        fingerprint=spec.fingerprint,
        outcome=_outcome(spec, obs),
        eos_to_first_audio_ms=(
            compute_eos_to_first_audio_ms(
                first_audio, obs.stream_start, spec.speech_end_ms
            )
            if first_audio is not None and obs.stream_start is not None
            else None
        ),
        answer_after_tool_ms=obs.answer_after_tool_ms,
        onset_to_interrupted_ms=obs.onset_to_interrupted_ms,
        setup_ms=(obs.first_event_t - obs.began) * 1000
        if obs.first_event_t is not None
        else None,
        duration_s=obs.duration_s,
        pacing_ok=sender.pacing_ok if sender is not None else True,
        setup_failed=obs.error is not None and obs.first_event_t is None,
        attempts=attempts,
        tool_calls=obs.tool_calls,
        commit_results=obs.commit_results,
        interrupted=obs.interrupted,
        close_code=getattr(attempt.arm, "close_code", None),
        usage=obs.usage,
        score=score,
        before=obs.before,
        after=obs.after,
        metrics={
            "followup_sent": obs.followup_sent,
            "interrupt_sent": obs.interrupt_sent,
            "last_audio_t": obs.last_audio_t,
            "last_audio_before_interrupted_t": obs.last_audio_before_interrupted_t,
            "interrupt_onset_t": obs.interrupt_onset_t,
            "audio_ms_while_tool_pending": obs.audio_ms_while_tool_pending,
            "late_tool_results": obs.late_tool_results,
            "trace": obs.trace,
            "heard": _spoken_text(obs.heard),
            "said": _spoken_text(obs.said),
        },
    )
