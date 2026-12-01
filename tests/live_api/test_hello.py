"""The first real connection: stream one English question and expect audio back."""

import asyncio

import pytest

from evals import corpus
from evals.paced_sender import send_wav
from evals.profiles import SPIKE_INSTRUCTION
from gva.agent import build_voice_agent
from gva.live.bridge import AdkArm
from gva.live.runconfig import LiveSettings

pytestmark = pytest.mark.live

TIMEOUT_S = 45


async def test_hello_streams_audio_back():
    agent = build_voice_agent([], SPIKE_INSTRUCTION)
    arm = AdkArm(agent, LiveSettings())
    start_ms, end_ms = corpus.clip_bounds("general/G01.wav")
    await arm.start("hello-test-session")

    sender = asyncio.create_task(
        send_wav(
            arm, corpus.clip_path("general/G01.wav"), end_ms, speech_start_ms=start_ms
        )
    )
    audio_bytes = 0
    errors = []

    async def listen():
        nonlocal audio_bytes
        async for event in arm.events():
            if event.kind == "audio":
                audio_bytes += len(event.data)
            elif event.kind == "error":
                errors.append(event.data)
                return
            elif event.kind == "turn_complete" and audio_bytes:
                return

    try:
        await asyncio.wait_for(listen(), timeout=TIMEOUT_S)
    finally:
        sender.cancel()
        await arm.close()

    assert not errors, errors
    assert audio_bytes > 0
