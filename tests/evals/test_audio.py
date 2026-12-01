import wave
from pathlib import Path

import pytest

from evals.audio import pcm_rms, wav_to_pcm_chunks


def _write_wav(
    path: Path, *, frames: int, rate: int = 16000, channels: int = 1
) -> Path:
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(channels)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(b"\x01\x00" * frames * channels)
    return path


def test_chunks_1280_bytes(tmp_path):
    # 700 frames = 1400 bytes: one full 1,280-byte chunk and one zero-padded chunk.
    path = _write_wav(tmp_path / "a.wav", frames=700)
    chunks = list(wav_to_pcm_chunks(str(path)))
    assert [len(c) for c in chunks] == [1280, 1280]
    assert chunks[1][-8:] == bytes(8)  # padding is zeros
    assert chunks[0][:2] == b"\x01\x00"


def test_rejects_non_16k_mono(tmp_path):
    wrong_rate = _write_wav(tmp_path / "rate.wav", frames=640, rate=8000)
    stereo = _write_wav(tmp_path / "stereo.wav", frames=640, channels=2)
    with pytest.raises(ValueError):
        list(wav_to_pcm_chunks(str(wrong_rate)))
    with pytest.raises(ValueError):
        list(wav_to_pcm_chunks(str(stereo)))


def test_rms_of_silence_is_zero():
    assert pcm_rms(bytes(1280)) == 0.0
    assert pcm_rms(b"") == 0.0
    loud = (32767).to_bytes(2, "little", signed=True) * 640
    assert pcm_rms(loud) == pytest.approx(32767 / 32768, abs=1e-4)
