"""The strict submission renderer: no missing variable and no null value reaches the output."""

import jinja2
import pytest

from tools import render_submission
from tools.render_submission import RenderError

PRODUCT = {
    "cells": [],
    "cost": {
        "n": 4,
        "median_wo_cost_lo_usd": 0.05,
        "median_wo_cost_hi_usd": 0.20,
        "median_call_minutes": 2.0,
    },
}
ASSUMPTIONS = {
    "usd_inr": 90.0,
    "human_cost_per_min_inr": {"low": 3.0, "mid": 6.0, "high": 12.0},
    "source_note": "assumed",
}
GE_LEVEL = {"level": 0, "artefacts": [], "wording": "E0 wording"}


def render(template, assumptions=ASSUMPTIONS, product=PRODUCT):
    return render_submission.render_template(
        template, product=product, stress={}, assumptions=assumptions, ge_level=GE_LEVEL, prices_as_of="2026-12-05"
    )


def test_missing_metric_raises():
    with pytest.raises(jinja2.UndefinedError):
        render("{{ m.product.no_such_metric }}")
    assert render("{{ m.product.cost.n }} cells, level {{ g.level }}, prices {{ prices_as_of }}") == (
        "4 cells, level 0, prices 2026-12-05"
    )


def test_accuracy_macro_prints_set_label_and_interval():
    synthetic = render("{{ acc({'k': 8, 'n': 10, 'set': 'synthetic'}) }}")
    assert synthetic == "8 of 10 (95% CI 0.49 to 0.94; synthetic TTS audio, n=10)"
    real = render("{{ acc({'k': 9, 'n': 12, 'set': 'real'}) }}")
    assert real.startswith("9 of 12 (95% CI ") and real.endswith("; real voice, n=12)")


def test_accuracy_macro_prints_counts_only_below_8_trials():
    assert render("{{ acc({'k': 3, 'n': 5, 'set': 'synthetic'}) }}") == (
        "3 of 5 (synthetic TTS audio, n=5; no interval shown)"
    )


def test_null_human_cost_fails_when_referenced():
    unknown = {**ASSUMPTIONS, "human_cost_per_min_inr": {"low": None, "mid": None, "high": None}}
    with pytest.raises(RenderError):
        render("{{ econ.lo.mid['0.5'] }}", assumptions=unknown)
    # A null that the template never prints is not an error.
    assert render("no economics here", assumptions=unknown) == "no economics here"

    known = render("{{ econ.hi.mid['0.5'].break_even_containment }}")
    assert float(known) == pytest.approx(0.20 / (6.0 * 2.0 / 90.0))
