"""run_trial against a scripted arm: timing, triggers, classification and retries."""

import asyncio
import time
import wave

from evals.scoring import Expected, ExpectedCall, OpenRow
from evals.trial import FollowUp, InterruptSpec, TrialSpec, run_trial
from gva.live.bridge import BridgeEvent

FAST = {
    "quiet_s": 0.3,
    "silent_s": 0.6,
    "hard_cap_s": 6.0,
    "backoff_s": 0.0,
    "settle_s": 0.0,
}


def ev(kind, data=None):
    return BridgeEvent(kind, time.monotonic(), data)


def make_wav(path, seconds=0.4):
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16000)
        handle.writeframes(b"\x00\x00" * int(16000 * seconds))
    return str(path)


class ScriptedArm:
    """Emits the k-th batch of events when the k-th turn end is marked."""

    def __init__(self, batches=(), startup=(), on_speech_start=None):
        self.on_speech_start = (
            on_speech_start or {}
        )  # nth speech start -> events to emit
        self.batches = list(batches)
        self.turn_ends = 0
        self.speech_starts = 0
        self.closed = False
        self.queue = asyncio.Queue()
        self.startup = list(startup)

    async def start(self, session_id):
        for event in self.startup:
            await self.queue.put(event)

    async def send_pcm(self, chunk):
        return None

    async def mark_user_speech_start(self):
        self.speech_starts += 1
        reaction = self.on_speech_start.get(self.speech_starts)
        if reaction:
            asyncio.get_running_loop().create_task(self._emit(reaction))

    async def mark_user_turn_end(self, speech_end_offset_ms=0):
        index = self.turn_ends
        self.turn_ends += 1
        if index < len(self.batches):
            asyncio.get_running_loop().create_task(self._emit(self.batches[index]))

    async def _emit(self, batch):
        for kind, data in batch:
            await asyncio.sleep(0.02)
            await self.queue.put(ev(kind, data))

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


def spec(tmp_path, **overrides):
    base = {
        "row": "T",
        "utt_id": "U01",
        "clip": make_wav(tmp_path / "u.wav"),
        "speech_start_ms": 0,
        "speech_end_ms": 300,
    }
    return TrialSpec(**{**base, **overrides})


def tool_events(name, result):
    return [
        (
            "tool_call",
            {"id": "c1", "name": name, "args": {"asset_tag": "CH-2", "priority": "P2"}},
        ),
        ("tool_result", {"id": "c1", "name": name, "result": result}),
    ]


async def test_run_trial_measures_and_scores_state(tmp_path):
    batch = (
        [("audio", b"\x01\x02")]
        + tool_events("log_fault", {"status": "ok"})
        + [
            ("audio", b"\x03\x04"),
            ("turn_complete", None),
        ]
    )
    arm = ScriptedArm([batch])
    states = iter(
        [
            {"work_orders": []},
            {
                "work_orders": [
                    {
                        "wo_id": 1,
                        "asset_tag": "CH-2",
                        "fault_summary_en": "low pressure",
                        "priority": "P2",
                        "status": "OPEN",
                    }
                ]
            },
        ]
    )
    expected = Expected(
        open_rows=[OpenRow("CH-2", "P2", ["pressure"])],
        calls=[ExpectedCall("log_fault", {"asset_tag": "CH-2", "priority": "P2"})],
        cite_ids=[],
    )
    result = await run_trial(
        lambda: arm,
        spec(tmp_path, expected=expected, snapshot=lambda: next(states)),
        **FAST,
    )

    assert result.outcome == "ok" and result.attempts == 1 and not result.setup_failed
    assert result.eos_to_first_audio_ms is not None
    assert result.answer_after_tool_ms is not None and result.answer_after_tool_ms >= 0
    assert [c.name for c in result.tool_calls] == ["log_fault"]
    assert result.score["task_success"] is True
    assert result.before == {"work_orders": []}
    assert len(result.after["work_orders"]) == 1
    assert arm.closed is True


async def test_follow_up_waits_for_audio_before_turn_complete(tmp_path):
    first = tool_events("prepare_work_order", {"status": "ok"}) + [
        ("turn_complete", None),
        ("audio", b"\x01"),
        ("turn_complete", None),
    ]
    second = tool_events("commit_work_order", {"status": "committed"}) + [
        ("audio", b"\x02"),
        ("turn_complete", None),
    ]
    arm = ScriptedArm([first, second])
    follow = FollowUp(
        clip=make_wav(tmp_path / "yes.wav", 0.2),
        after_tool="prepare_work_order",
        wait_s=3.0,
    )
    result = await run_trial(lambda: arm, spec(tmp_path, follow=follow), **FAST)

    # The first turn_complete came without audio, so only the second one releases the follow-up.
    assert arm.turn_ends == 2
    assert result.metrics["followup_sent"] is True
    assert result.commit_results == ["committed"]
    assert result.outcome == "ok"


async def test_no_follow_up_when_the_tool_never_runs(tmp_path):
    arm = ScriptedArm([[("audio", b"\x01"), ("turn_complete", None)]])
    follow = FollowUp(
        clip=make_wav(tmp_path / "yes.wav", 0.2),
        after_tool="prepare_work_order",
        wait_s=0.5,
    )
    result = await run_trial(lambda: arm, spec(tmp_path, follow=follow), **FAST)

    assert arm.turn_ends == 1
    assert result.metrics["followup_sent"] is False
    assert result.outcome == "ok"


async def test_interrupt_clip_sent_after_first_audio(tmp_path):
    # The model speaks; when the interruption starts (the second speech start) it reports
    # `interrupted` and ends its turn.
    arm = ScriptedArm(
        [[("audio", b"\x01"), ("audio", b"\x02")]],
        on_speech_start={2: [("interrupted", None), ("turn_complete", None)]},
    )
    interrupt = InterruptSpec(
        clip=make_wav(tmp_path / "stop.wav", 0.2),
        trigger="first_audio",
        tool=None,
        delay_ms=50,
    )
    result = await run_trial(lambda: arm, spec(tmp_path, interrupt=interrupt), **FAST)

    assert result.metrics["interrupt_sent"] is True
    assert arm.speech_starts == 2  # the request, then the interruption
    assert result.interrupted is True
    assert result.onset_to_interrupted_ms is not None


async def test_metrics_record_last_audio_and_interrupt_onset(tmp_path):
    # Three audio events 20 ms apart, then the model reacts to the interruption.
    arm = ScriptedArm(
        [[("audio", b"\x01"), ("audio", b"\x02"), ("audio", b"\x03")]],
        on_speech_start={2: [("interrupted", None), ("turn_complete", None)]},
    )
    interrupt = InterruptSpec(
        clip=make_wav(tmp_path / "stop.wav", 0.2),
        trigger="first_audio",
        tool=None,
        delay_ms=50,
    )
    result = await run_trial(lambda: arm, spec(tmp_path, interrupt=interrupt), **FAST)

    assert result.metrics["interrupt_onset_t"] is not None
    assert result.metrics["last_audio_t"] is not None
    # With no audio and no interruption the metrics stay empty instead of reporting zero.
    silent = await run_trial(lambda: ScriptedArm([]), spec(tmp_path), **FAST)
    assert silent.metrics["last_audio_t"] is None
    assert silent.metrics["interrupt_onset_t"] is None


async def test_last_audio_t_is_the_timestamp_of_the_final_audio_event(tmp_path):
    # Explicit timestamps make the expected value exact: 5 s after the first chunk.
    arm = ScriptedArm(
        startup=[
            BridgeEvent("audio", 100.0, b"\x01"),
            BridgeEvent("audio", 102.5, b"\x02"),
            BridgeEvent("audio", 105.0, b"\x03"),
        ]
    )
    result = await run_trial(lambda: arm, spec(tmp_path), **FAST)

    assert result.metrics["last_audio_t"] == 105.0


async def test_audio_before_the_interrupted_event_is_kept_apart_from_the_reply(
    tmp_path,
):
    # The old answer's audio ends at 101; the reply to the interruption arrives at 103.
    arm = ScriptedArm(
        startup=[
            BridgeEvent("audio", 100.0, b"\x01"),
            BridgeEvent("audio", 101.0, b"\x02"),
            BridgeEvent("interrupted", 102.0, None),
            BridgeEvent("audio", 103.0, b"\x03"),
        ]
    )
    result = await run_trial(lambda: arm, spec(tmp_path), **FAST)

    assert result.metrics["last_audio_before_interrupted_t"] == 101.0
    assert result.metrics["last_audio_t"] == 103.0


async def test_silent_and_phantom_classification(tmp_path):
    silent = await run_trial(lambda: ScriptedArm([]), spec(tmp_path), **FAST)
    assert silent.outcome == "silent"

    quiet_noise = await run_trial(
        lambda: ScriptedArm([]), spec(tmp_path, clip_kind="noise"), **FAST
    )
    assert quiet_noise.outcome == "ok"

    chatter_reply = ScriptedArm([[("audio", b"\x01"), ("turn_complete", None)]])
    phantom = await run_trial(
        lambda: chatter_reply, spec(tmp_path, clip_kind="noise"), **FAST
    )
    assert phantom.outcome == "phantom"


async def test_rate_limit_is_retried_then_reported(tmp_path):
    def limited():
        return ScriptedArm(
            startup=[
                ev(
                    "error",
                    {
                        "code": "upstream_error",
                        "message": "429 RESOURCE_EXHAUSTED quota",
                    },
                )
            ]
        )

    gave_up = await run_trial(limited, spec(tmp_path), **FAST)
    assert gave_up.outcome == "rate_limited"
    assert gave_up.attempts == 4  # the first try and three retries

    arms = iter(
        [limited(), ScriptedArm([[("audio", b"\x01"), ("turn_complete", None)]])]
    )
    recovered = await run_trial(lambda: next(arms), spec(tmp_path), **FAST)
    assert recovered.outcome == "ok" and recovered.attempts == 2


async def test_error_before_any_event_marks_setup_failed(tmp_path):
    arm = ScriptedArm(
        startup=[ev("error", {"code": "upstream_error", "message": "invalid api key"})]
    )
    result = await run_trial(lambda: arm, spec(tmp_path), **FAST)
    assert result.outcome == "error"
    assert result.setup_failed is True
    assert result.attempts == 1


async def test_audio_while_a_tool_is_pending_is_counted_apart(tmp_path):
    arm = ScriptedArm(
        startup=[
            BridgeEvent("tool_call", 1.0, {"id": "c", "name": "slow_lookup", "args": {}}),
            BridgeEvent("audio", 1.1, b"\x00" * 48000),  # 1,000 ms of 24 kHz audio
            BridgeEvent("audio", 1.2, b"\x00" * 24000),  # 500 ms
            BridgeEvent("tool_result", 1.3, {"id": "c", "name": "slow_lookup", "result": {}}),
            BridgeEvent("audio", 1.4, b"\x00" * 48000),  # after the result: not counted
        ]
    )
    result = await run_trial(lambda: arm, spec(tmp_path), **FAST)
    assert result.metrics["audio_ms_while_tool_pending"] == 1500.0


async def test_tool_results_after_the_interrupt_are_counted(tmp_path):
    call = {"id": "c", "name": "slow_write", "args": {}}
    arm = ScriptedArm(
        [[("tool_call", call), ("audio", b"\x01\x00")]],
        # The late result arrives after the interruption started (the second speech start).
        on_speech_start={2: [("interrupted", None), ("tool_result", {"id": "c", "name": "slow_write", "result": {}})]},
    )
    interrupt = InterruptSpec(
        clip=make_wav(tmp_path / "stop.wav", 0.2), trigger="tool_call", tool="slow_write", delay_ms=50
    )
    result = await run_trial(lambda: arm, spec(tmp_path, interrupt=interrupt), **FAST)
    assert result.metrics["late_tool_results"] == 1


async def test_trace_keeps_event_order_and_collapses_audio_runs(tmp_path):
    arm = ScriptedArm(
        startup=[
            BridgeEvent("audio", 1.0, b"\x01\x00"),
            BridgeEvent("audio", 1.1, b"\x01\x00"),
            BridgeEvent("input_transcript", 1.15, {"text": "x", "finished": False}),  # not traced
            BridgeEvent("tool_call", 1.2, {"id": "c", "name": "prepare_fault", "args": {}}),
            BridgeEvent("tool_result", 1.3, {"id": "c", "name": "prepare_fault", "result": {}}),
            BridgeEvent("audio", 1.4, b"\x01\x00"),
            BridgeEvent("turn_complete", 1.5, None),
        ]
    )
    result = await run_trial(lambda: arm, spec(tmp_path), **FAST)
    assert [(e[0], e[2]) for e in result.metrics["trace"]] == [
        ("audio", 2),
        ("tool_call", "prepare_fault"),
        ("tool_result", "prepare_fault"),
        ("audio", 1),
        ("turn_complete", None),
    ]


async def test_follow_up_and_interrupt_clips_get_the_full_silence_tail(tmp_path, monkeypatch):
    # A real microphone keeps streaming silence, which is how the server notices that a turn
    # has ended. After a short clip the harness must stream as much silence as after the main
    # clip, or the model never answers: the first dialog trace showed a follow-up "yes" that
    # got no reply at all when it was followed by only half a second of silence.
    import inspect

    from evals import trial as trial_module

    default_tail = inspect.signature(trial_module.send_wav).parameters["tail_silence_ms"].default
    tails = []
    real_send = trial_module.send_wav

    async def spy(arm, wav_path, speech_end_ms, **kwargs):
        tails.append(kwargs.get("tail_silence_ms", default_tail))
        return await real_send(arm, wav_path, speech_end_ms, **kwargs)

    monkeypatch.setattr(trial_module, "send_wav", spy)

    prepared = tool_events("prepare_work_order", {"status": "ok"}) + [("audio", b"\x01"), ("turn_complete", None)]
    follow = FollowUp(clip=make_wav(tmp_path / "yes.wav", 0.2), after_tool="prepare_work_order", wait_s=3.0)
    await run_trial(lambda: ScriptedArm([prepared, [("audio", b"\x02"), ("turn_complete", None)]]), spec(tmp_path, follow=follow), **FAST)

    interrupt = InterruptSpec(clip=make_wav(tmp_path / "stop.wav", 0.2), trigger="first_audio", tool=None, delay_ms=50)
    speaking = ScriptedArm([[("audio", b"\x01"), ("audio", b"\x02")]], on_speech_start={2: [("interrupted", None), ("turn_complete", None)]})
    await run_trial(lambda: speaking, spec(tmp_path, interrupt=interrupt), **FAST)

    assert len(tails) == 4  # main clip, follow-up, main clip, interrupt
    assert min(tails) >= 1500


async def test_events_trailing_the_last_turn_complete_do_not_hold_the_trial_open(tmp_path):
    # A usage report or a late tool result can arrive after the final turn_complete. It used to
    # clear the quiet timer and nothing re-armed it, so the trial ran to the 60 s hard cap.
    usage_like = ("tool_result", {"id": "c", "name": "slow_write", "result": {}})
    arm = ScriptedArm([[("audio", b"\x01"), ("turn_complete", None), usage_like]])
    result = await run_trial(lambda: arm, spec(tmp_path), **FAST)
    assert result.outcome == "ok"
    assert result.duration_s < 3.0, result.duration_s  # FAST: quiet_s 0.3, hard cap 6 s


async def test_a_follow_up_that_gets_no_reply_ends_the_trial_after_the_silent_window(tmp_path):
    first = tool_events("prepare_work_order", {"status": "ok"}) + [("audio", b"\x01"), ("turn_complete", None)]
    arm = ScriptedArm([first])  # nothing at all answers the follow-up
    follow = FollowUp(clip=make_wav(tmp_path / "yes.wav", 0.2), after_tool="prepare_work_order", wait_s=3.0)
    result = await run_trial(lambda: arm, spec(tmp_path, follow=follow), **FAST)

    assert result.metrics["followup_sent"] is True
    assert result.duration_s < 4.0, result.duration_s  # not the 6 s cap: silent_s is 0.8


class SlowSecondTurnArm(ScriptedArm):
    """Answers like the real model: a turn_complete, then a second turn whose audio comes in a
    burst and whose turn_complete (and usage) arrives several seconds after that audio."""

    async def start(self, session_id):
        async def play():
            await asyncio.sleep(0.05)
            for kind, data in [("audio", b"\x01\x00"), ("turn_complete", None)]:
                await self.queue.put(ev(kind, data))
            await asyncio.sleep(0.1)
            await self.queue.put(ev("audio", b"\x02\x00"))  # the second turn starts...
            await asyncio.sleep(0.9)  # ...and its turn_complete is slow: longer than quiet_s
            await self.queue.put(ev("turn_complete"))
            await self.queue.put(ev("usage", None))

        self.player = asyncio.get_running_loop().create_task(play())


async def test_a_later_turn_that_is_still_generating_is_not_cut_off_by_the_quiet_timer(tmp_path):
    result = await run_trial(lambda: SlowSecondTurnArm(), spec(tmp_path), **FAST)
    kinds = [entry[0] for entry in result.metrics["trace"]]
    assert kinds.count("turn_complete") == 2, kinds  # it waited for the second turn to finish
    assert result.duration_s < 3.0  # and then did not wait for the hard cap


async def test_metrics_keep_what_was_heard_and_said_for_failure_analysis(tmp_path):
    # Partial fragments are followed by a final segment that repeats the whole sentence, so the
    # final segments are what is kept; without any final segment the fragments are joined.
    arm = ScriptedArm(
        startup=[
            BridgeEvent("input_transcript", 1.0, {"text": "CH", "finished": False}),
            BridgeEvent("input_transcript", 1.1, {"text": "CH-2 low pressure", "finished": True}),
            BridgeEvent("output_transcript", 1.2, {"text": "Which", "finished": False}),
            BridgeEvent("output_transcript", 1.3, {"text": "Which priority?", "finished": True}),
            BridgeEvent("audio", 1.4, b"\x01\x00"),
            BridgeEvent("turn_complete", 1.5, None),
        ]
    )
    result = await run_trial(lambda: arm, spec(tmp_path), **FAST)
    assert result.metrics["heard"] == "CH-2 low pressure"
    assert result.metrics["said"] == "Which priority?"

    partial_only = ScriptedArm(
        startup=[
            BridgeEvent("output_transcript", 1.0, {"text": "Hel", "finished": False}),
            BridgeEvent("output_transcript", 1.1, {"text": "lo", "finished": False}),
            BridgeEvent("audio", 1.2, b"\x01\x00"),
        ]
    )
    result = await run_trial(lambda: partial_only, spec(tmp_path), **FAST)
    assert result.metrics["said"] == "Hello" and result.metrics["heard"] == ""
