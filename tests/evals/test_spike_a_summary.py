"""build_summary: how logged trials become the rows of spikeA/summary.json."""

import json

from evals.runlog import RunLog
from evals.suites import spike_a


def trial(row, **overrides):
    base = {
        "type": "trial",
        "row": row,
        "set": "synthetic",
        "cond": "clean",
        "variant": "V1",
        "utt_id": "G01",
        "rep": 0,
        "followup": None,
        "fingerprint": "fp",
        "outcome": "ok",
        "eos_to_first_audio_ms": 1500.0,
        "answer_after_tool_ms": None,
        "onset_to_interrupted_ms": None,
        "setup_ms": 4000.0,
        "setup_failed": False,
        "pacing_ok": True,
        "interrupted": False,
        "score": None,
        "metrics": {},
    }
    return {**base, **overrides}


def make_log(tmp_path, trials, notes=()):
    log = RunLog(tmp_path)
    lines = [json.dumps(t) for t in [*trials, *({"type": "note", **n} for n in notes)]]
    log.events_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return log


def test_s1_counts_connects_and_the_rest_stay_pending(tmp_path):
    trials = [trial("S1", rep=i, setup_ms=4000.0 + i) for i in range(9)]
    trials.append(trial("S1", rep=9, setup_ms=None, setup_failed=True, outcome="error"))
    rows = spike_a.build_summary(make_log(tmp_path, trials))["rows"]

    assert rows["S1"]["success"] == 9 and rows["S1"]["n"] == 10
    assert rows["S1"]["metrics"]["p50"] == 4004.0  # median of the nine setup times
    assert rows["S2"]["status"] == "pending" and rows["S11"]["status"] == "pending"


def test_s6_and_s6b_come_from_the_same_trials(tmp_path):
    seen = trial(
        "S6",
        rep=0,
        interrupted=True,
        onset_to_interrupted_ms=420.0,
        metrics={
            "interrupt_onset_t": 10.0,
            "last_audio_before_interrupted_t": 10.3,
            "last_audio_t": 12.0,
        },
    )
    rows = spike_a.build_summary(make_log(tmp_path, [seen]))["rows"]
    assert rows["S6"]["success"] == 1
    assert abs(rows["S6"]["metrics"]["p50"] - 300.0) < 1e-6  # cut-off, not the reply
    assert abs(rows["S6"]["metrics"]["to_last_audio_p50"] - 2000.0) < 1e-6
    assert rows["S6b"]["metrics"]["p50"] == 420.0

    quiet = trial("S6", interrupted=False, metrics={"interrupt_onset_t": 10.0})
    none_seen = spike_a.build_summary(make_log(tmp_path / "b", [quiet]))["rows"]
    assert none_seen["S6b"]["status"] == "SKIPPED: no interrupted events"
    assert none_seen["S6"]["metrics"]["interrupted_seen"] == 0


def test_s7_tuned_repeat_is_skipped_when_haan_responds_9_or_more(tmp_path):
    haan = [
        trial(
            "S7.haan",
            rep=i,
            utt_id="haan",
            eos_to_first_audio_ms=1200.0 if i < 9 else None,
        )
        for i in range(10)
    ]
    rows = spike_a.build_summary(make_log(tmp_path, haan))["rows"]
    assert rows["S7.haan"]["metrics"]["responds"] == 9
    assert rows["S7.haan.tuned"]["status"].startswith("SKIPPED: haan responded 9 of 10")

    weak = [
        trial(
            "S7.haan",
            rep=i,
            utt_id="haan",
            eos_to_first_audio_ms=1200.0 if i < 5 else None,
        )
        for i in range(10)
    ]
    pending = spike_a.build_summary(make_log(tmp_path / "w", weak))["rows"]
    assert pending["S7.haan.tuned"]["status"] == "pending"  # waiting for the tuned run


def test_s11_row_reads_the_call_note(tmp_path):
    result = {
        "fingerprint": "fp",
        "usage_mode": "cumulative",
        "minutes": 5.5,
        "cost_lo_usd": 0.1,
        "cost_hi_usd": 0.2,
        "cost_per_min_lo_usd": 0.02,
        "cost_per_min_hi_usd": 0.04,
        "turns": [{"completed": True}, {"completed": False}],
    }
    log = make_log(tmp_path, [], notes=[{"row": "S11", "s11": result}])
    row = spike_a.build_summary(log)["rows"]["S11"]
    assert row["status"] == "ok" and row["n"] == 2 and row["success"] == 1
    assert row["result"]["usage_mode"] == "cumulative"
    assert row["metrics"]["cost_per_min_hi_usd"] == 0.04
