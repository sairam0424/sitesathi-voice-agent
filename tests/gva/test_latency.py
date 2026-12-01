"""The server's time-to-first-audio tracker: anchor back-dating, tool turns and groups."""

from gva.latency import LatencyTracker


def test_first_audio_is_measured_from_the_back_dated_anchor():
    tracker = LatencyTracker()
    tracker.on_user_turn_end(arrival_t=100.0, offset_ms=320)  # speech ended at 99.68
    frame = tracker.on_audio(t=101.18)

    assert frame is not None and frame["type"] == "latency"
    assert abs(frame["last_ms"] - 1500.0) < 1e-6
    assert frame["with_tool"] is False
    assert tracker.on_audio(t=101.30) is None  # only the first audio of a turn reports


def test_tool_turns_are_counted_in_their_own_group_at_turn_complete():
    tracker = LatencyTracker()
    tracker.on_user_turn_end(10.0, 0)
    tracker.on_tool_call()
    frame = tracker.on_audio(11.0)
    assert (
        frame["with_tool"] is True and frame["groups"]["tool"]["n"] == 0
    )  # not counted yet
    tracker.on_turn_complete()

    tracker.on_user_turn_end(20.0, 0)
    tracker.on_audio(20.8)
    tracker.on_tool_call()  # the call came after the first audio: the turn still counts as tool
    tracker.on_turn_complete()

    groups = tracker.groups()
    assert groups["tool"]["n"] == 2 and groups["no_tool"]["n"] == 0
    assert groups["no_tool"] == {
        "n": 0,
        "p50_ms": None,
        "p95_ms": None,
        "indicative": True,
    }
    assert abs(groups["tool"]["p50_ms"] - 800.0) < 1e-6  # the lower of 800 and 1000
    assert groups["tool"]["indicative"] is True


def test_audio_without_a_user_turn_end_is_ignored():
    tracker = LatencyTracker()
    assert tracker.on_audio(5.0) is None  # for example a greeting before anyone spoke
    tracker.on_turn_complete()
    assert tracker.groups()["no_tool"]["n"] == 0
