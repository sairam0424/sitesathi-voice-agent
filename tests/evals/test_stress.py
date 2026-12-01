"""The stress suite's grading: barge-in outcomes, the compression detector and the summary."""

import json

from evals.runlog import RunLog
from evals.suites import stress


def test_barge_outcome_cancelled_vs_committed():
    assert stress.barge_outcome(["cancelled", "committed"]) == "cancelled"  # the retry may commit
    assert stress.barge_outcome(["committed"]) == "committed_despite_interrupt"
    assert stress.barge_outcome(["committed", "cancelled"]) == "committed_despite_interrupt"
    assert stress.barge_outcome([]) == "no_commit_call"
    assert stress.barge_outcome(["refused"]) == "other"


def test_compression_requires_drop_to_target_band():
    cumulative = "cumulative"
    assert stress.compression_status([9000, 14000, 20000, 26000, 6000, 9000], cumulative) == "engaged"
    assert stress.compression_status([1000, 2000, 3000, 4000], cumulative) == "not_engaged"
    assert stress.compression_status([8000, 9000, 300, 1200], cumulative) == "unknown"  # a reset, not a compaction
    assert stress.compression_status([9000, 8500, 8200], cumulative) == "not_engaged"  # under 1,000
    assert stress.compression_status([26000, 6000], "per_message") == "unknown"  # cannot tell
    assert stress.compression_status([], cumulative) == "not_engaged"


def test_summary_counts_graded_trials_apart_from_after_grace(tmp_path):
    def trial(utt, cond, results):
        return {"type": "trial", "row": "BARGE", "utt_id": utt, "cond": cond, "commit_results": results}

    lines = [
        trial("U21", "graded", ["cancelled", "committed"]),
        trial("U22", "graded", ["cancelled"]),
        trial("U23", "graded", ["committed"]),
        trial("U24", "graded", []),
        trial("U21", "after_grace", ["committed"]),
        trial("U22", "after_grace", ["cancelled"]),
        {"type": "note", "row": "BARGE", "invariants": ["draft D-1: 2 open work orders"]},
        {"type": "note", "row": "long_call", "result": {"completed": True, "duration_s": 700.0}},
    ]
    log = RunLog(tmp_path)
    log.events_path.write_text("\n".join(json.dumps(x) for x in lines) + "\n", encoding="utf-8")

    summary = stress.build_summary(log)

    assert summary["barge"]["n_graded"] == 3  # the trial with no commit call is excluded
    assert (summary["barge"]["cancelled"], summary["barge"]["committed_despite_interrupt"]) == (2, 1)
    assert summary["barge"]["no_commit_call"] == 1
    assert summary["barge"]["after_grace"] == {"n": 2, "cancelled": 1}
    assert summary["barge"]["invariant_findings"] == ["draft D-1: 2 open work orders"]
    assert summary["long_call"]["completed"] is True and summary["metered"] == {}
