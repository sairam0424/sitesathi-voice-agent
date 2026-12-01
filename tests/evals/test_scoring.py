import inspect

from evals.scoring import (
    Expected,
    ExpectedCall,
    OpenRow,
    ToolCallRec,
    expected_from_spike,
    score_trial,
)

EXPECTED = Expected(
    open_rows=[OpenRow("CH-2", "P2", ["low pressure", "pressure"])],
    calls=[ExpectedCall("log_fault", {"asset_tag": "CH-2", "priority": "P2"})],
    cite_ids=[],
)
EMPTY = {"work_orders": [], "drafts": []}


def wo(wo_id, tag="CH-2", priority="P2", summary="low pressure alarm", status="OPEN"):
    return {
        "wo_id": wo_id,
        "asset_tag": tag,
        "fault_summary_en": summary,
        "priority": priority,
        "status": status,
    }


def test_state_beats_transcript():
    row = {
        "spike_expected": {
            "asset_tag": "CH-2",
            "priority": "P2",
            "fault_keywords": ["low pressure", "pressure"],
        }
    }
    assert expected_from_spike(row) == EXPECTED
    assert "transcript" not in inspect.signature(score_trial).parameters

    after = {"work_orders": [wo(1)], "drafts": []}
    score = score_trial(EXPECTED, [], EMPTY, after)
    assert score.task_success is True  # the database says it happened
    assert (
        score.tool_name_ok is False
    )  # no tool call was recorded; that does not decide success


def test_extra_open_row_fails_task():
    after = {"work_orders": [wo(1), wo(2)], "drafts": []}
    score = score_trial(EXPECTED, [], EMPTY, after)
    assert score.task_success is False
    assert score.extra_open_rows == 1


def test_correction_final_value_wins():
    expected_p1 = Expected(
        open_rows=[OpenRow("CH-2", "P1", ["pressure"])],
        calls=[ExpectedCall("log_fault", {"asset_tag": "CH-2", "priority": "P1"})],
        cite_ids=[],
    )
    good = {"work_orders": [wo(1, tag="ch 2", priority="P1")], "drafts": []}
    bad = {"work_orders": [wo(1, priority="P2")], "drafts": []}
    calls_final = [
        ToolCallRec(
            "log_fault",
            {"asset_tag": "ch 2", "priority": "P1", "fault_summary_en": "x"},
            0.0,
        )
    ]
    calls_stale = [
        ToolCallRec("log_fault", {"asset_tag": "CH-2", "priority": "P2"}, 0.0)
    ]

    assert score_trial(expected_p1, calls_final, EMPTY, good).task_success is True
    assert score_trial(expected_p1, calls_final, EMPTY, good).args_ok is True
    assert score_trial(expected_p1, calls_stale, EMPTY, bad).task_success is False
    assert score_trial(expected_p1, calls_stale, EMPTY, bad).args_ok is False


def test_stale_draft_not_a_failure():
    after = {"work_orders": [wo(1)], "drafts": [{"draft_id": "D-1", "status": "DRAFT"}]}
    score = score_trial(EXPECTED, [], EMPTY, after)
    assert score.task_success is True
    assert score.stale_drafts == 1

    no_drafts_key = {"work_orders": [wo(1)]}
    assert (
        score_trial(EXPECTED, [], {"work_orders": []}, no_drafts_key).stale_drafts == 0
    )


def test_cite_hit_from_search_results():
    expected = Expected(open_rows=[], calls=[], cite_ids=["MAN-1.2"])
    snapshot = {"work_orders": [], "drafts": []}
    assert (
        score_trial(expected, [], snapshot, snapshot, ["MAN-1.2", "TKT-1001"]).cite_hit
        is True
    )
    assert score_trial(expected, [], snapshot, snapshot, ["TKT-1001"]).cite_hit is False
    assert score_trial(expected, [], snapshot, snapshot).cite_hit is False
