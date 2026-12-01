"""The completeness check and the row summariser behind docs/spike-results.md."""

import json

from evals import report


def write_summary(tmp_path, rows, events=()):
    summary = tmp_path / "summary.json"
    summary.write_text(
        json.dumps({"schema": 1, "suite": "spike_a", "rows": rows}), encoding="utf-8"
    )
    lines = [json.dumps({"type": "trial", **event}) for event in events]
    (tmp_path / "events.jsonl").write_text("\n".join(lines), encoding="utf-8")
    return str(summary)


def ok_row(**metrics):
    return {
        "status": "ok",
        "n": 10,
        "success": 10,
        "metrics": {"p50": 1500.0, "p95": 2100.0, **metrics},
        "fingerprints": ["f1"],
    }


def trial(row, cond, fingerprint, pacing_ok=True, ms=1500.0, outcome="ok"):
    return {
        "row": row,
        "cond": cond,
        "fingerprint": fingerprint,
        "pacing_ok": pacing_ok,
        "eos_to_first_audio_ms": ms,
        "outcome": outcome,
    }


def test_pending_row_fails(tmp_path):
    rows = {"S1": ok_row(), "S2": {"status": "pending", "n": 0, "success": 0}}
    path = write_summary(tmp_path, rows)

    problems = report.check(path)
    assert any("S2" in p and "pending" in p for p in problems)
    assert report.check(path, allow_pending=True) == []
    # `--only` limits the check to the rows asked for, and matches by row id prefix.
    assert report.check(path, only=["S1"]) == []


def test_skipped_with_reason_passes(tmp_path):
    rows = {
        "S6b": {"status": "SKIPPED: no interrupted events", "n": 10, "success": 0},
        "S6": ok_row(),
    }
    assert report.check(write_summary(tmp_path, rows)) == []

    bare = write_summary(tmp_path, {"S6b": {"status": "SKIPPED", "n": 0, "success": 0}})
    assert any("reason" in p for p in report.check(bare))


def test_mixed_fingerprints_within_a_row_condition_fail(tmp_path):
    rows = {"S3": ok_row()}
    events = [
        trial("S3", "clean", "aaa"),
        trial("S3", "clean", "bbb"),  # same row and condition, different configuration
        trial("S3", "snr5", "ccc"),  # a different condition may differ
    ]
    problems = report.check(write_summary(tmp_path, rows, events))
    assert len(problems) == 1
    assert (
        "S3" in problems[0] and "clean" in problems[0] and "fingerprint" in problems[0]
    )

    consistent = [trial("S3", "clean", "aaa"), trial("S3", "snr5", "ccc")]
    assert report.check(write_summary(tmp_path, rows, consistent)) == []


def test_row_skipped_pacing_over_10_percent():
    mostly_fine = [trial("S2", "clean", "f") for _ in range(9)] + [
        trial("S2", "clean", "f", pacing_ok=False)
    ]
    assert report.summarize_trials(mostly_fine)["status"] == "ok"  # exactly 10%

    too_many = [trial("S2", "clean", "f") for _ in range(8)] + [
        trial("S2", "clean", "f", pacing_ok=False) for _ in range(2)
    ]
    summary = report.summarize_trials(too_many)
    assert summary["status"] == "SKIPPED: pacing"
    assert summary["n"] == 10

    ok = report.summarize_trials(mostly_fine)
    assert ok["metrics"]["p50"] == 1500.0 and ok["metrics"]["indicative"] is True
    assert ok["success"] == 10 and ok["fingerprints"] == ["f"]


def test_trace_or_result_row_is_complete(tmp_path):
    rows = {
        "SC": {
            "status": "ok",
            "n": 5,
            "success": 5,
            "metrics": {},
            "result": {"rows": 1},
        },
        "DT1": {"status": "ok", "n": 1, "success": 1, "metrics": {}, "trace": ["a"]},
    }
    assert report.check(write_summary(tmp_path, rows)) == []

    empty = {"S4b": {"status": "ok", "n": 20, "success": 3, "metrics": {}}}
    problems = report.check(write_summary(tmp_path, empty))
    assert any("S4b" in p and "numbers" in p for p in problems)


def test_render_keeps_small_numbers_readable_and_lists_rows_not_run(tmp_path):
    rows = {
        "S11": {
            "status": "ok", "n": 20, "success": 20,
            "metrics": {"cost_lo_usd": 0.25655, "cost_per_min_lo_usd": 0.0469, "minutes": 5.47, "p50": 1497.3},
        },
        "S2": {"status": "pending", "n": 0, "success": 0, "metrics": {}},
        "S3": {"status": "pending", "n": 0, "success": 0, "metrics": {}},
    }
    path = write_summary(tmp_path, rows)

    text = report.render([path])

    assert "cost_lo_usd = 0.2566" in text and "cost_per_min_lo_usd = 0.0469" in text
    assert "minutes = 5.47" in text and "1,497" in text
    assert "| S2" not in text and "| S3" not in text  # not results, so not table rows
    assert "Rows not run in this summary: S2, S3" in text
