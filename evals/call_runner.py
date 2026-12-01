"""Run one multi-turn call through an arm and keep each turn's audio and usage apart.

The microphone stays open for the whole call: between clips the runner streams paced
silence, as a browser would, so the metered input matches a real call.
"""

import asyncio
import time
import uuid
import wave
from collections import defaultdict
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

import yaml

from evals.audio import CHUNK_BYTES
from evals.corpus import clip_bounds, clip_path
from evals.paced_sender import SLOT_S, send_wav
from gva.costs import UsageRec

TAIL_SILENCE_S = 1.5  # send_wav's default silence after a clip
OUTPUT_BYTES_PER_S = 48_000  # 24 kHz, 16-bit, mono


@dataclass(frozen=True)
class CallTurn:
    clip: str  # relative to evals/audio
    pause_after_s: float


@dataclass
class TurnRecord:
    index: int
    clip: str
    sent_s: float = 0.0
    out_audio_bytes: int = 0
    tool_calls: int = 0
    usage_recs: list[UsageRec] = field(default_factory=list)
    completed: bool = False

    @property
    def usage(self) -> UsageRec | None:
        """The last usage record seen during this turn."""
        return self.usage_recs[-1] if self.usage_recs else None

    @property
    def usage_events(self) -> int:
        return len(self.usage_recs)


@dataclass
class CallResult:
    turns: list[TurnRecord] = field(default_factory=list)
    usage_log: list[UsageRec] = field(default_factory=list)
    duration_s: float = 0.0
    error: dict | None = None


def load_call(path: str) -> list[CallTurn]:
    with open(path, encoding="utf-8") as handle:
        document = yaml.safe_load(handle)
    return [CallTurn(t["clip"], float(t["pause_after_s"])) for t in document["turns"]]


def _clip_seconds(path: str) -> float:
    with wave.open(path, "rb") as handle:
        return handle.getnframes() / handle.getframerate()


async def stream_silence(
    arm: Any,
    seconds: float,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> None:
    """Send paced 40 ms silence chunks for `seconds` on an absolute schedule."""
    start = clock()
    for index in range(int(seconds / SLOT_S)):
        wait = start + index * SLOT_S - clock()
        if wait > 0:
            await sleep(wait)
        await arm.send_pcm(bytes(CHUNK_BYTES))


class _Collector:
    """Files each model event under the turn being played when it arrives."""

    def __init__(self, result: CallResult) -> None:
        self.result = result
        self.current: TurnRecord | None = None
        self.turn_done = asyncio.Event()

    async def run(self, arm: Any) -> None:
        async for event in arm.events():
            self._file(event)
        self.turn_done.set()

    def _file(self, event: Any) -> None:
        turn = self.current
        if event.kind == "error":
            self.result.error = event.data
            self.turn_done.set()
        elif turn is None:
            return
        elif event.kind == "audio":
            turn.out_audio_bytes += len(event.data)
        elif event.kind == "tool_call":
            turn.tool_calls += 1
        elif event.kind == "usage":
            turn.usage_recs.append(event.data)
            self.result.usage_log.append(event.data)
        elif event.kind == "turn_complete":
            turn.completed = True
            self.turn_done.set()


async def run_call(
    arm_factory: Callable[[], Any],
    turns: Sequence[CallTurn],
    *,
    turn_timeout_s: float = 30.0,
    settle_s: float = 1.0,
) -> CallResult:
    """Play `turns` in one session. A turn the model never completes is recorded as
    not completed after `turn_timeout_s`, and the call carries on."""
    result = CallResult()
    arm = arm_factory()
    collector = _Collector(result)
    began = time.monotonic()
    await arm.start("call-" + uuid.uuid4().hex[:12])
    pump = asyncio.create_task(collector.run(arm))
    try:
        for index, turn in enumerate(turns):
            if result.error:
                break
            await _play_turn(
                arm, collector, result, index, turn, turn_timeout_s, settle_s
            )
    finally:
        result.duration_s = time.monotonic() - began
        await arm.close()
        await asyncio.gather(pump, return_exceptions=True)
    return result


async def _play_turn(
    arm: Any,
    collector: _Collector,
    result: CallResult,
    index: int,
    turn: CallTurn,
    timeout_s: float,
    settle_s: float,
) -> None:
    record = TurnRecord(index=index, clip=turn.clip)
    result.turns.append(record)
    collector.current = record
    collector.turn_done.clear()

    path = clip_path(turn.clip)
    start_ms, end_ms = clip_bounds(turn.clip)
    await send_wav(arm, path, end_ms, speech_start_ms=start_ms)
    record.sent_s = _clip_seconds(path) + TAIL_SILENCE_S
    try:
        await asyncio.wait_for(collector.turn_done.wait(), timeout_s)
    except TimeoutError:
        pass
    await asyncio.sleep(settle_s)  # a usage message can trail the turn_complete
    await stream_silence(arm, turn.pause_after_s)
    record.sent_s += turn.pause_after_s


def collapse_turn_usage(turns: Sequence[TurnRecord], mode: str) -> list[UsageRec]:
    """One usage record per turn for cost bounds: the last report if the model sends a
    running total, otherwise this turn's reports added up."""
    collapsed = []
    for turn in turns:
        if not turn.usage_recs:
            continue
        if mode == "cumulative":
            collapsed.append(turn.usage_recs[-1])
        else:
            collapsed.append(
                UsageRec(
                    turn=turn.index,
                    prompt=_summed(turn.usage_recs, "prompt"),
                    output=_summed(turn.usage_recs, "output"),
                )
            )
    return collapsed


def _summed(recs: Sequence[UsageRec], field_name: str) -> dict[str, int]:
    total: dict[str, int] = defaultdict(int)
    for rec in recs:
        for modality, tokens in getattr(rec, field_name).items():
            total[modality] += tokens
    return dict(total)
