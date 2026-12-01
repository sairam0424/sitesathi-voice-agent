"""Unit economics: the formulas and their input checks."""

import pytest

from gva import economics


def test_break_even_containment_formula():
    result = economics.unit_economics(ai_cost_per_call_usd=0.15, human_cost_per_call_usd=1.0, containment=0.5)
    assert result["break_even_containment"] == pytest.approx(0.15)
    assert set(result) == {"ai_cost_per_call", "blended_cost_per_call", "cost_per_resolved", "break_even_containment"}
    assert result["blended_cost_per_call"] == pytest.approx(0.15 + 0.5 * 1.0)


def test_resolved_cost_formula():
    result = economics.unit_economics(0.15, 1.0, 0.5)
    assert result["cost_per_resolved"] == pytest.approx(0.30)
    assert economics.human_cost_per_call_usd(rate_inr_per_min=6.0, minutes=5.0, usd_inr=90.0) == pytest.approx(30.0 / 90.0)


def test_rejects_invalid_inputs():
    with pytest.raises(ValueError):
        economics.unit_economics(0.15, 1.0, 0.0)
    with pytest.raises(ValueError):
        economics.unit_economics(0.15, 1.0, 1.2)
    with pytest.raises(ValueError):
        economics.unit_economics(0.15, 0.0, 0.5)
    with pytest.raises(ValueError):
        economics.unit_economics(-1.0, 1.0, 0.5)
    assert economics.unit_economics(0.0, 1.0, 1.0)["cost_per_resolved"] == 0.0  # a free AI call is allowed
