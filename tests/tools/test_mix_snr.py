import math
import subprocess
import sys
import wave
from array import array
from pathlib import Path

import pytest

from tools.mix_snr import mean_db, mix

ROOT = Path(__file__).resolve().parents[2]


def _tone(
    path: Path, *, seconds: float = 1.0, freq: float = 300.0, amplitude: float = 0.3
) -> Path:
    rate = 16000
    samples = array(
        "h",
        (
            int(32767 * amplitude * math.sin(2 * math.pi * freq * n / rate))
            for n in range(int(rate * seconds))
        ),
    )
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(samples.tobytes())
    return path


def _samples(path: Path) -> array:
    with wave.open(str(path), "rb") as handle:
        data = array("h")
        data.frombytes(handle.readframes(handle.getnframes()))
        return data


def _difference(mixed: Path, clean: Path, out: Path) -> Path:
    a, b = _samples(mixed), _samples(clean)
    diff = array("h", (x - y for x, y in zip(a, b, strict=True)))
    with wave.open(str(out), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16000)
        handle.writeframes(diff.tobytes())
    return out


def test_usage_error_exit_2():
    result = subprocess.run(
        [sys.executable, "-m", "tools.mix_snr"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2
    assert "usage" in result.stderr.lower()


def test_output_is_16k_mono_s16le(tmp_path):
    speech = _tone(tmp_path / "speech.wav")
    out = tmp_path / "mixed.wav"
    mix(str(speech), str(out), 10.0)
    with wave.open(str(out), "rb") as handle:
        assert (
            handle.getframerate(),
            handle.getnchannels(),
            handle.getsampwidth(),
        ) == (16000, 1, 2)


def test_measured_snr_within_1_5_db(tmp_path):
    speech = _tone(tmp_path / "speech.wav")
    for target in (15.0, 5.0):
        out = tmp_path / f"mixed{int(target)}.wav"
        mix(str(speech), str(out), target)
        noise = _difference(out, speech, tmp_path / f"noise{int(target)}.wav")
        measured = mean_db(str(speech)) - mean_db(str(noise))
        assert measured == pytest.approx(target, abs=1.5)


def test_noise_file_option(tmp_path):
    speech = _tone(tmp_path / "speech.wav")
    noise_source = _tone(tmp_path / "noise_source.wav", freq=1700.0, amplitude=0.2)
    out = tmp_path / "mixed.wav"
    mix(str(speech), str(out), 8.0, noise=str(noise_source))
    residual = _difference(out, speech, tmp_path / "residual.wav")

    # The added noise should be (a scaled copy of) the supplied file: highly correlated.
    a, b = _samples(residual), _samples(noise_source)
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))
    assert dot / norm > 0.95
