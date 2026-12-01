"""Send a WAV to an arm at real-time pace, marking where speech starts and ends."""

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from evals.audio import CHUNK_BYTES, wav_to_pcm_chunks

SLOT_S = 0.04  # one 640-sample chunk = 40 ms
# A send later than this against its schedule marks the clip as badly paced.
# Measured on an idle harness (12 clips): the worst single-chunk lag per clip had median
# 14.8 ms and maximum 70.7 ms, so the plan's first guess of 20 ms flagged a quarter of
# ordinary clips. 100 ms is above that jitter and still catches a real event-loop stall.
LAG_LIMIT_S = 0.100


@dataclass(frozen=True)
class SendResult:
    stream_start: float
    pacing_ok: bool


async def send_wav(
    arm: Any,
    wav_path: str,
    speech_end_ms: int,
    tail_silence_ms: int = 1500,
    speech_start_ms: int = 0,
    ptt: bool = False,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> SendResult:
    """Send 40 ms chunks on a monotonic deadline schedule, then silence.

    At `speech_start_ms` it marks the start of speech and at `speech_end_ms` the end
    of the user's turn; in push-to-talk mode the same moments become manual activity
    start and end. Silence follows the clip for `tail_silence_ms` so the model's own
    end-of-speech detection can fire. `pacing_ok` is False if any send ran later than
    its slot by more than LAG_LIMIT_S (100 ms).
    """
    chunks = list(wav_to_pcm_chunks(wav_path))
    chunks += [bytes(CHUNK_BYTES)] * (tail_silence_ms // 40)

    start = clock()
    pacing_ok = True
    speech_started = False
    turn_ended = False
    for index, chunk in enumerate(chunks):
        deadline = start + index * SLOT_S
        wait = deadline - clock()
        if wait > 0:
            await sleep(wait)
        if clock() - deadline > LAG_LIMIT_S:
            pacing_ok = False

        offset_ms = index * 40
        if not speech_started and offset_ms >= speech_start_ms:
            speech_started = True
            await arm.mark_user_speech_start()
            if ptt:
                await arm.activity_start()
        if not turn_ended and offset_ms >= speech_end_ms:
            turn_ended = True
            await arm.mark_user_turn_end(0)
            if ptt:
                await arm.activity_end()
        await arm.send_pcm(chunk)

    if not turn_ended:  # the clip was shorter than its stated end of speech
        await arm.mark_user_turn_end(0)
        if ptt:
            await arm.activity_end()
    return SendResult(stream_start=start, pacing_ok=pacing_ok)
