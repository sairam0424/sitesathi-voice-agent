"""The multi-turn call runner and the rule that picks USAGE_MODE from its usage log."""

import asyncio
import time
import wave

from evals import call_runner
from evals.usage_mode import decide_usage_mode
from gva.costs import UsageRec
from gva.live.bridge import BridgeEvent


def ev(kind, data=None):
    return BridgeEvent(kind, time.monotonic(), data)


def make_wav(path, seconds):
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16000)
        handle.writeframes(b"\x00\x00" * int(16000 * seconds))
    return str(path)


class CallArm:
    """Replies to every marked turn end with audio, a usage record and turn_complete."""

    def __init__(self):
        self.queue = asyncio.Queue()
        self.turn_ends = 0
        self.sent_bytes = 0
        self.closed = False

    async def start(self, session_id):
        return None

    async def send_pcm(self, chunk):
        self.sent_bytes += len(chunk)

    async def mark_user_speech_start(self):
        return None

    async def mark_user_turn_end(self, speech_end_offset_ms=0):
        self.turn_ends += 1
        index = self.turn_ends
        usage = UsageRec(
            turn=index,
            prompt={"AUDIO": 100 * index, "TEXT": 0},
            output={"AUDIO": 50, "TEXT": 0},
        )
        for item in (
            ev("audio", b"\x01" * 48000),
            ev("usage", usage),
            ev("turn_complete"),
        ):
            await self.queue.put(item)

    async def activity_start(self):
        return None

    async def activity_end(self):
        return None

    async def events(self):
        while True:
            event = await self.queue.get()
            if event is None:
                return
            yield event

    async def close(self):
        if not self.closed:
            self.closed = True
            await self.queue.put(None)


async def test_run_call_groups_audio_and_usage_by_turn(tmp_path, monkeypatch):
    clip = make_wav(tmp_path / "c.wav", 0.4)
    monkeypatch.setattr(call_runner, "clip_path", lambda relative: clip)
    monkeypatch.setattr(call_runner, "clip_bounds", lambda relative: (0, 300))
    arm = CallArm()
    turns = [call_runner.CallTurn("general/G01.wav", 0.2)] * 2

    result = await call_runner.run_call(
        lambda: arm, turns, turn_timeout_s=3.0, settle_s=0.05
    )

    assert [t.completed for t in result.turns] == [True, True]
    assert [t.out_audio_bytes for t in result.turns] == [
        48000,
        48000,
    ]  # one second each
    assert [t.usage.prompt["AUDIO"] for t in result.turns] == [100, 200]
    assert [t.usage_events for t in result.turns] == [1, 1]
    assert len(result.usage_log) == 2 and arm.closed is True
    # 0.4 s clip + 1.5 s tail + 0.2 s of streamed silence, per turn.
    assert abs(result.turns[0].sent_s - 2.1) < 0.05
    assert arm.sent_bytes > 0


async def test_run_call_gives_up_on_a_silent_turn_and_carries_on(tmp_path, monkeypatch):
    clip = make_wav(tmp_path / "c.wav", 0.2)
    monkeypatch.setattr(call_runner, "clip_path", lambda relative: clip)
    monkeypatch.setattr(call_runner, "clip_bounds", lambda relative: (0, 100))

    class MuteArm(CallArm):
        async def mark_user_turn_end(self, speech_end_offset_ms=0):
            self.turn_ends += 1

    arm = MuteArm()
    result = await call_runner.run_call(
        lambda: arm,
        [call_runner.CallTurn("x.wav", 0.0)] * 2,
        turn_timeout_s=0.2,
        settle_s=0.0,
    )
    assert [t.completed for t in result.turns] == [False, False]
    assert result.error is None


def turn(prompt_total, sent_s, prev_out_s):
    return {"prompt_total": prompt_total, "sent_s": sent_s, "prev_out_s": prev_out_s}


def test_cumulative_when_totals_grow_by_the_audio_estimate():
    # Each increase is 25 tokens per second of (audio sent + previous output audio).
    turns = [
        turn(1000, 8.0, 0.0),
        turn(1000 + 25 * (8.0 + 4.0), 8.0, 4.0),
        turn(1000 + 25 * 24.0, 8.0, 4.0),
    ]
    mode, detail = decide_usage_mode(turns)
    assert mode == "cumulative"
    assert detail["non_decreasing"] is True and detail["all_within_tolerance"] is True


def test_per_message_when_totals_fall_or_jump():
    falling = [turn(1000, 8.0, 0.0), turn(400, 8.0, 4.0), turn(900, 8.0, 4.0)]
    assert decide_usage_mode(falling)[0] == "per_message"

    off_estimate = [
        turn(1000, 8.0, 0.0),
        turn(2500, 8.0, 4.0),
    ]  # +1500 against an estimate of 300
    mode, detail = decide_usage_mode(off_estimate)
    assert mode == "per_message" and detail["all_within_tolerance"] is False


def test_per_message_when_a_turn_has_no_usage():
    mode, detail = decide_usage_mode([turn(1000, 8.0, 0.0), turn(None, 8.0, 4.0)])
    assert mode == "per_message" and "no usage" in detail["reason"]


def test_collapse_turn_usage_depends_on_the_reporting_mode():
    first = UsageRec(turn=0, prompt={"AUDIO": 100, "TEXT": 5}, output={"AUDIO": 10, "TEXT": 0})
    second = UsageRec(turn=0, prompt={"AUDIO": 40, "TEXT": 0}, output={"AUDIO": 20, "TEXT": 0})
    record = call_runner.TurnRecord(index=0, clip="x.wav", usage_recs=[first, second])

    assert call_runner.collapse_turn_usage([record], "cumulative") == [second]
    summed = call_runner.collapse_turn_usage([record], "per_message")[0]
    assert dict(summed.prompt) == {"AUDIO": 140, "TEXT": 5}
    assert dict(summed.output) == {"AUDIO": 30, "TEXT": 0}
    assert call_runner.collapse_turn_usage([call_runner.TurnRecord(1, "y.wav")], "cumulative") == []
