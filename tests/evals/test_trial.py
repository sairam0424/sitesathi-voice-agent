import wave

import pytest

from evals.paced_sender import send_wav
from evals.trial import compute_eos_to_first_audio_ms, fingerprint
from gva.live.runconfig import LiveSettings

CHUNK_SECONDS = 0.04


class FakeClock:
    """A clock that only moves when something sleeps."""

    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now

    async def sleep(self, seconds):
        self.now += seconds


class RecordingArm:
    def __init__(self, clock, send_cost=0.0):
        self.clock = clock
        self.send_cost = send_cost
        self.calls = []  # (name, seconds since the first call)
        self.origin = None

    def _note(self, name):
        if self.origin is None:
            self.origin = self.clock()
        self.calls.append((name, round(self.clock() - self.origin, 3)))

    async def send_pcm(self, chunk):
        self._note("pcm")
        self.clock.now += self.send_cost

    async def mark_user_speech_start(self):
        self._note("speech_start")

    async def mark_user_turn_end(self, speech_end_offset_ms=0):
        self._note(f"turn_end:{speech_end_offset_ms}")

    async def activity_start(self):
        self._note("activity_start")

    async def activity_end(self):
        self._note("activity_end")

    def marks(self):
        return [(n, t) for n, t in self.calls if n != "pcm"]


def make_wav(path, seconds=0.8):
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16000)
        handle.writeframes(b"\x00\x00" * int(16000 * seconds))
    return str(path)


def test_eos_anchor_from_schedule():
    # First audio at t=12.0 s, stream began at t=10.0 s, speech ended 1,500 ms into the clip.
    assert compute_eos_to_first_audio_ms(12.0, 10.0, 1500) == pytest.approx(500.0)


async def test_pacing_flag_set_when_send_lags(tmp_path):
    wav = make_wav(tmp_path / "a.wav")

    clock = FakeClock()
    steady = RecordingArm(clock)
    result = await send_wav(
        steady, wav, 400, tail_silence_ms=0, clock=clock, sleep=clock.sleep
    )
    assert result.pacing_ok is True

    clock = FakeClock()
    slow = RecordingArm(
        clock, send_cost=0.1
    )  # each send takes 100 ms, far over the 40 ms slot
    result = await send_wav(
        slow, wav, 400, tail_silence_ms=0, clock=clock, sleep=clock.sleep
    )
    assert result.pacing_ok is False


def test_fingerprint_changes_with_vad_and_language():
    base = {
        "instruction": "be brief",
        "tool_names": ["log_fault"],
        "parameter_names": {"log_fault": ["asset_tag", "fault_summary_en", "priority"]},
    }
    same_a = fingerprint(LiveSettings(), **base)
    same_b = fingerprint(LiveSettings(), **base)
    assert same_a == same_b and len(same_a) == 64
    assert fingerprint(LiveSettings(vad_tuned=True), **base) != same_a
    assert fingerprint(LiveSettings(language_code="en-IN"), **base) != same_a
    assert fingerprint(LiveSettings(), **{**base, "instruction": "be brief."}) != same_a


async def test_send_wav_marks_user_turn_end_at_scheduled_eos(tmp_path):
    wav = make_wav(tmp_path / "a.wav")
    clock = FakeClock()
    arm = RecordingArm(clock)
    result = await send_wav(
        arm, wav, 400, tail_silence_ms=200, clock=clock, sleep=clock.sleep
    )

    marks = dict(arm.marks())
    assert marks["turn_end:0"] == pytest.approx(0.4, abs=0.001)
    assert result.stream_start == pytest.approx(100.0)
    pcm_count = sum(1 for n, _ in arm.calls if n == "pcm")
    assert pcm_count == 20 + 5  # 0.8 s of audio plus 200 ms of tail silence, 40 ms each


async def test_send_wav_marks_speech_start(tmp_path):
    wav = make_wav(tmp_path / "a.wav")
    clock = FakeClock()
    arm = RecordingArm(clock)
    await send_wav(
        arm,
        wav,
        400,
        tail_silence_ms=0,
        speech_start_ms=120,
        ptt=True,
        clock=clock,
        sleep=clock.sleep,
    )

    marks = arm.marks()
    assert marks == [
        ("speech_start", pytest.approx(0.12, abs=0.001)),
        ("activity_start", pytest.approx(0.12, abs=0.001)),
        ("turn_end:0", pytest.approx(0.4, abs=0.001)),
        ("activity_end", pytest.approx(0.4, abs=0.001)),
    ]
