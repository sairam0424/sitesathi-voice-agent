"""Unit economics for an AI-handled call against a human-handled one.

Plain arithmetic over numbers the caller supplies; nothing here is measured. The AI cost
comes from the product summary and the human cost from assumptions the owner fills in.
"""


def human_cost_per_call_usd(rate_inr_per_min: float, minutes: float, usd_inr: float) -> float:
    """What a human-handled call of `minutes` costs, in dollars."""
    return rate_inr_per_min * minutes / usd_inr


def unit_economics(
    ai_cost_per_call_usd: float, human_cost_per_call_usd: float, containment: float
) -> dict[str, float]:
    """Cost figures at a given containment rate (the share of calls the AI resolves alone).

    blended: the AI call always happens, and the unresolved share still needs a human.
    per resolved: the AI spend divided by the share it resolves.
    break-even: the containment at which the blended cost equals the human cost.
    """
    ai, human, resolved = ai_cost_per_call_usd, human_cost_per_call_usd, containment
    if ai < 0:
        raise ValueError("the AI cost per call cannot be negative")
    if human <= 0:
        raise ValueError("the human cost per call must be positive")
    if not 0 < resolved <= 1:
        raise ValueError("containment must be above 0 and at most 1")
    return {
        "ai_cost_per_call": ai,
        "blended_cost_per_call": ai + (1 - resolved) * human,
        "cost_per_resolved": ai / resolved,
        "break_even_containment": ai / human,
    }
