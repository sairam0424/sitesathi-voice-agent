"""spike_b.build_summary: how logged trials become the Spike B rows."""

import json

from evals.runlog import RunLog
from evals.suites import spike_b


def trial(row, **overrides):
    base = {
        "type": "trial", "row": row, "set": "synthetic", "cond": "clean", "variant": "V1",
        "utt_id": "G01", "rep": 0, "followup": None, "lang": "english", "fingerprint": "fp",
        "outcome": "ok", "eos_to_first_audio_ms": 1500.0, "onset_to_interrupted_ms": None,
        "pacing_ok": True, "interrupted": False, "score": None, "tool_calls": [],
        "before": None, "after": None, "close_code": None, "metrics": {},
    }
    return {**base, **overrides}


def make_log(tmp_path, trials):
    log = RunLog(tmp_path)
    log.events_path.write_text("\n".join(json.dumps(t) for t in trials) + "\n", encoding="utf-8")
    return log


def test_s13_rows_report_audio_while_the_tool_is_pending(tmp_path):
    trials = []
    for behavior, values in {"unset": [0, 0, 400], "BLOCKING": [0, 100, 0], "NON_BLOCKING": [2500, 3000, 2800]}.items():
        for rep, value in enumerate(values):
            trials.append(
                trial(f"S13.{behavior}", rep=rep, tool_calls=[{"name": "slow_lookup"}],
                      metrics={"audio_ms_while_tool_pending": float(value)})
            )
    rows = spike_b.build_summary(make_log(tmp_path, trials))["rows"]

    assert rows["S13.NON_BLOCKING"]["metrics"]["p50"] == 2800.0
    assert rows["S13.BLOCKING"]["metrics"]["tool_called"] == 3
    assert spike_b.s13_medians(trials) == {"unset": 0.0, "BLOCKING": 0.0, "NON_BLOCKING": 2800.0}
    assert rows["SC"]["status"] == "pending"


def sc_trial(rep, before, after, late):
    return trial(
        "SC", rep=rep, interrupted=True, onset_to_interrupted_ms=400.0, utt_id="U01",
        before={"work_orders": [{}] * before}, after={"work_orders": [{}] * after},
        metrics={"late_tool_results": late},
    )


def test_sc_row_states_whether_the_tool_finished_after_the_interrupt(tmp_path):
    rows = spike_b.build_summary(make_log(tmp_path, [sc_trial(0, 0, 1, 1), sc_trial(1, 0, 1, 1)]))["rows"]
    assert rows["SC"]["result"]["line"] == "adk: tool_completed_after_interrupt=True rows_written=1"
    assert rows["SC"]["metrics"]["late_tool_results"] == 2 and rows["SC"]["metrics"]["p50"] == 400.0

    missed = spike_b.build_summary(make_log(tmp_path / "m", [sc_trial(0, 0, 1, 1), sc_trial(1, 0, 0, 0)]))["rows"]
    assert "tool_completed_after_interrupt=False" in missed["SC"]["result"]["line"]


def test_accuracy_rows_split_by_language_and_skip_missing_recordings(tmp_path):
    trials = [
        trial("S4S5.clean", utt_id="U01", lang="hinglish", score={"task_success": True, "tool_name_ok": True, "args_ok": True}),
        trial("S4S5.clean", utt_id="U02", lang="hinglish", outcome="silent", score={"task_success": False}),
        trial("S4S5.clean", utt_id="U05", lang="tamil", score={"task_success": True, "tool_name_ok": True, "args_ok": False}),
    ]
    rows = spike_b.build_summary(make_log(tmp_path, trials))["rows"]
    clean = rows["S4S5.clean"]
    assert (clean["n"], clean["success"], clean["metrics"]["silent"]) == (3, 2, 1)
    assert clean["by_lang"]["hinglish"] == {"n": 2, "k": 1, "silent": 1, "tool_name_ok": 1, "args_ok": 1}
    assert clean["by_lang"]["tamil"]["args_ok"] == 0
    assert rows["S4S5.real"]["status"].startswith("SKIPPED: no recordings")
    assert rows["S4S5.snr5"]["status"] == "pending"


def test_noise_ptt_and_dialog_rows(tmp_path):
    noise = [trial("S9", utt_id=f"N0{n}", outcome="phantom" if n == 1 else "ok") for n in range(1, 5)]
    ptt = [trial("S9b", utt_id=f"U0{n}", score={"task_success": n <= 8}) for n in range(1, 10)]
    dt1 = [
        trial(
            "DT1", utt_id="U01", score={"task_success": True},
            metrics={"trace": [["tool_call", 900, "prepare_fault"], ["turn_complete", 4000, None], ["turn_complete", 9000, None]]},
        )
    ]
    rows = spike_b.build_summary(make_log(tmp_path, noise + ptt + dt1))["rows"]

    assert rows["S9"]["metrics"]["phantom"] == 1 and rows["S9"]["metrics"]["phantom_rate"] == 0.25
    assert rows["S9b"]["success"] == 8 and rows["S9b"]["metrics"]["pass_bar"] == 8
    assert rows["DT1"]["metrics"]["turn_completes"] == 2 and rows["DT1"]["trace"][0][2] == "prepare_fault"
