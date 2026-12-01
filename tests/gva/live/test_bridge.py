import asyncio
import itertools

import pytest
from google.adk.events import Event
from google.genai import types

from gva.costs import UsageRec
from gva.live.bridge import AdkArm, warm_up
from gva.live.runconfig import LiveSettings

AUTHOR = "gva_voice"
HOLD = object()  # script marker: keep the run open until the arm closes it
PAUSE = object()  # script marker: wait briefly, so the test can send input first


class FakeRunner:
    """Stands in for ADK's Runner: replays a script from run_live."""

    def __init__(self, script):
        self.script = script
        self.queue = None
        self.call = None

    async def run_live(self, **kwargs):
        self.call = kwargs
        self.queue = kwargs["live_request_queue"]
        for item in self.script:
            if item is PAUSE:
                await asyncio.sleep(0.1)
            elif item is HOLD:
                await asyncio.sleep(3600)
            elif isinstance(item, Exception):
                raise item
            else:
                yield item


def audio_event(data=b"\x01\x02" * 8):
    blob = types.Blob(data=data, mime_type="audio/pcm;rate=24000")
    return Event(
        author=AUTHOR, content=types.Content(parts=[types.Part(inline_data=blob)])
    )


async def collect(arm, limit=3.0):
    async def run():
        return [event async for event in arm.events()]

    return await asyncio.wait_for(run(), timeout=limit)


def make_arm(script):
    runner = FakeRunner(script)
    return AdkArm(
        agent=object(), settings=LiveSettings(), runner_factory=lambda agent: runner
    ), runner


async def test_adk_events_map_to_bridge_kinds():
    call = types.FunctionCall(
        id="c1", name="search_knowledge", args={"query_en": "low pressure"}
    )
    response = types.FunctionResponse(
        id="c1", name="search_knowledge", response={"status": "ok"}
    )
    usage = types.GenerateContentResponseUsageMetadata(
        prompt_tokens_details=[
            types.ModalityTokenCount(
                modality=types.MediaModality.AUDIO, token_count=100
            )
        ],
        candidates_tokens_details=[
            types.ModalityTokenCount(modality=types.MediaModality.AUDIO, token_count=40)
        ],
    )
    script = [
        PAUSE,
        audio_event(),
        Event(
            author=AUTHOR,
            input_transcription=types.Transcription(text="CH-2", finished=False),
        ),
        Event(
            author=AUTHOR,
            output_transcription=types.Transcription(text="Okay", finished=True),
        ),
        Event(
            author=AUTHOR, content=types.Content(parts=[types.Part(function_call=call)])
        ),
        Event(
            author=AUTHOR,
            content=types.Content(parts=[types.Part(function_response=response)]),
        ),
        Event(author=AUTHOR, usage_metadata=usage),
        Event(author=AUTHOR, interrupted=True),
        Event(author=AUTHOR, turn_complete=True),
    ]
    arm, runner = make_arm(script)
    await arm.start("session-1")
    await arm.send_pcm(b"\x00" * 1280)
    events = await collect(arm)

    assert [e.kind for e in events] == [
        "audio",
        "input_transcript",
        "output_transcript",
        "tool_call",
        "tool_result",
        "usage",
        "interrupted",
        "turn_complete",
    ]
    assert events[0].data == b"\x01\x02" * 8
    assert events[1].data == {"text": "CH-2", "finished": False}
    assert events[3].data == {
        "id": "c1",
        "name": "search_knowledge",
        "args": {"query_en": "low pressure"},
    }
    assert events[4].data == {
        "id": "c1",
        "name": "search_knowledge",
        "result": {"status": "ok"},
    }
    assert isinstance(events[5].data, UsageRec)
    assert dict(events[5].data.prompt) == {"AUDIO": 100, "TEXT": 0}
    assert all(a.t <= b.t for a, b in itertools.pairwise(events))

    # The microphone chunk reached ADK as a 16 kHz PCM blob.
    request = await asyncio.wait_for(runner.queue.get(), timeout=1)
    assert request.blob.mime_type == "audio/pcm;rate=16000"
    assert request.blob.data == b"\x00" * 1280
    assert runner.call["session_id"] == "session-1"


async def test_queue_closed_on_upstream_error():
    arm, runner = make_arm([audio_event(), RuntimeError("boom")])
    await arm.start("session-2")
    events = await collect(arm)

    assert [e.kind for e in events] == ["audio", "error"]
    assert events[-1].data["code"] == "upstream_error"
    assert "boom" in events[-1].data["message"]
    assert arm.queue_closed is True
    assert runner.queue.closed is True


async def test_queue_closed_when_downstream_ends():
    arm, runner = make_arm([audio_event()])
    await arm.start("session-3")
    events = await collect(arm)

    assert [e.kind for e in events] == ["audio"]
    assert runner.queue.closed is True
    with pytest.raises(RuntimeError):
        await arm.start("session-3")  # an arm serves one session


async def test_close_is_idempotent():
    arm, runner = make_arm([audio_event(), HOLD])
    await arm.start("session-4")
    await asyncio.sleep(0.05)  # let the run begin so there is a live session to close
    await arm.close()
    await arm.close()  # second call must not raise

    assert runner.queue.closed is True
    assert arm.queue_closed is True
    leftovers = await collect(
        arm
    )  # must end instead of hanging (collect has a timeout)
    assert {e.kind for e in leftovers} <= {"audio"}
    await arm.close()


async def test_activity_signals_reach_the_queue():
    arm, runner = make_arm([HOLD])
    await arm.start("session-5")
    await arm.activity_start()
    await arm.activity_end()
    first = await asyncio.wait_for(runner.queue.get(), timeout=1)
    second = await asyncio.wait_for(runner.queue.get(), timeout=1)
    assert first.activity_start is not None
    assert second.activity_end is not None
    await arm.close()


async def test_warm_up_opens_and_closes_a_session_without_sending_audio():
    runner = FakeRunner([HOLD])
    await warm_up(object(), LiveSettings(), runner_factory=lambda agent: runner, settle_s=0.05)

    assert runner.call["session_id"].startswith("warm-up-")
    assert runner.queue.closed is True
    # Nothing was sent to the model: the only queued request is the close signal.
    request = await asyncio.wait_for(runner.queue.get(), timeout=1)
    assert request.blob is None and request.content is None


async def test_warm_up_ignores_upstream_errors():
    runner = FakeRunner([RuntimeError("no network")])
    await warm_up(object(), LiveSettings(), runner_factory=lambda agent: runner, settle_s=0.05)
    assert runner.queue.closed is True
