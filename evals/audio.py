"""WAV reading and loudness helpers for the evaluation harness."""

import math
import struct
import wave
from collections.abc import Iterator

CHUNK_BYTES = 1280  # 640 samples of 16-bit mono = 40 ms at 16 kHz
_REQUIRED = {"framerate": 16000, "nchannels": 1, "sampwidth": 2}


def wav_to_pcm_chunks(path: str) -> Iterator[bytes]:
    """Yield 1,280-byte chunks of 16 kHz mono 16-bit PCM from a WAV file.

    The last chunk is padded with zeros. This is a generator, so a wrong format
    raises ValueError when iteration starts.
    """
    with wave.open(path, "rb") as handle:
        actual = {
            "framerate": handle.getframerate(),
            "nchannels": handle.getnchannels(),
            "sampwidth": handle.getsampwidth(),
        }
        if actual != _REQUIRED:
            raise ValueError(f"expected 16 kHz mono 16-bit WAV, got {actual}")
        data = handle.readframes(handle.getnframes())

    for start in range(0, len(data), CHUNK_BYTES):
        chunk = data[start : start + CHUNK_BYTES]
        yield chunk + bytes(CHUNK_BYTES - len(chunk))


def pcm_rms(chunk: bytes) -> float:
    """RMS of little-endian int16 samples, scaled to 0..1 (0.0 for empty input)."""
    count = len(chunk) // 2
    if count == 0:
        return 0.0
    samples = struct.unpack(f"<{count}h", chunk[: count * 2])
    mean_square = sum(s * s for s in samples) / count
    return math.sqrt(mean_square) / 32768
