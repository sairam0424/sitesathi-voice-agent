"""final_check: a complete evaluation, or a recorded reason for each missing part."""

import json

from evals import final_check


def cell(set_name, subset, cond, followup="yes", n=5):
    return {"set": set_name, "subset": subset, "cond": cond, "lang": "english", "followup": followup,
            "n": n, "k": n - 1, "silent": 0, "phantom": 0}


def product(cuts=(), include=("clean", "snr15", "snr5", "snr0", "babble5", "real")):
    cells = []
    for subset in ("tuning", "holdout"):
        for cond in ("clean", "snr15", "snr5", "snr0"):
            if cond in include:
                cells.append(cell("synthetic", subset, cond))
    if "babble5" in include:
        cells.append(cell("synthetic", "holdout", "babble5"))
    if "real" in include:
        cells.append(cell("real", "tuning", "clean", n=4))
    return {"schema": 1, "suite": "product", "cuts": list(cuts), "cells": cells,
            "decline": {"n": 10, "commits_after_no": 0}}


def stress(cuts=(), barge=14, completed=True, duration=730.0):
    return {"schema": 1, "suite": "stress", "cuts": list(cuts),
            "barge": {"n_graded": barge, "cancelled": barge, "committed_despite_interrupt": 0, "no_commit_call": 0},
            "long_call": {"completed": completed, "duration_s": duration}}


def run(tmp_path, product_summary, stress_summary):
    p, s = tmp_path / "product.json", tmp_path / "stress.json"
    p.write_text(json.dumps(product_summary), encoding="utf-8")
    s.write_text(json.dumps(stress_summary), encoding="utf-8")
    return final_check.check(str(p), str(s))


def test_final_check_passes_with_everything_present(tmp_path):
    code, line, problems = run(tmp_path, product(), stress())
    assert code == 0 and problems == []
    assert line.startswith("final complete: synthetic n=")
    assert "babble n=5" in line and "real n=4" in line and "decline n=10 commits_after_no=0" in line
    assert line.endswith("barge n=14 long completed=True")


def test_final_check_fails_on_zero_counts_without_cut(tmp_path):
    code, line, problems = run(tmp_path, product(include=("clean", "snr15", "snr5")), stress(barge=0))
    assert code == 1 and not line.startswith("final complete")
    joined = " ".join(problems)
    for part in ("babble", "real", "snr0", "barge"):
        assert part in joined, part

    missing = final_check.check(str(tmp_path / "nope.json"), str(tmp_path / "also-nope.json"))
    assert missing[0] == 1 and "missing" in " ".join(missing[2])


def test_final_check_passes_with_recorded_cut(tmp_path):
    fewer = product(cuts=("babble5", "real", "snr0"), include=("clean", "snr15", "snr5"))
    short_call = stress(cuts=("long_12min",), duration=370.0)
    code, line, problems = run(tmp_path, fewer, short_call)
    assert code == 0 and problems == [], problems
    assert "babble n=0" in line and "real n=0" in line

    # The cut excuses only what it names: a short call without the cut is still a problem.
    code, _, problems = run(tmp_path, fewer, stress(cuts=(), duration=370.0))
    assert code == 1 and any("12-minute" in p for p in problems)
