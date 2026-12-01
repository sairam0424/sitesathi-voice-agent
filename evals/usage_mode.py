"""Decide whether the model reports usage per message or as a running total.

The rule is the one written into the plan for S11. 'cumulative' only when the prompt
token total never falls and every turn's increase is within 10% of what the audio
alone predicts (25 tokens per second of audio sent plus the previous turn's output
audio); anything else, including a turn with no usage record, is 'per_message'.
"""

from collections.abc import Mapping, Sequence
from itertools import pairwise

TOKENS_PER_AUDIO_SECOND = 25
TOLERANCE = 0.10


def estimated_new_tokens(turn: Mapping) -> float:
    return TOKENS_PER_AUDIO_SECOND * (turn["sent_s"] + turn["prev_out_s"])


def decide_usage_mode(turns: Sequence[Mapping]) -> tuple[str, dict]:
    """`turns` hold `prompt_total` (int or None), `sent_s` and `prev_out_s` per turn.

    The first turn has no earlier total to subtract from, so the tolerance test runs
    on turns 2 onward; the first only has to be present.
    """
    if len(turns) < 2:
        return "per_message", {"reason": "fewer than two turns"}
    if any(t["prompt_total"] is None for t in turns):
        return "per_message", {"reason": "a turn had no usage record"}

    totals = [t["prompt_total"] for t in turns]
    non_decreasing = all(b >= a for a, b in pairwise(totals))
    checks = []
    for previous, current in pairwise(turns):
        increase = current["prompt_total"] - previous["prompt_total"]
        estimate = estimated_new_tokens(current)
        checks.append(
            {
                "increase": increase,
                "estimate": estimate,
                "within": abs(increase - estimate) <= TOLERANCE * estimate,
            }
        )
    all_within = all(c["within"] for c in checks)
    mode = "cumulative" if non_decreasing and all_within else "per_message"
    return mode, {
        "non_decreasing": non_decreasing,
        "all_within_tolerance": all_within,
        "turns_within_tolerance": sum(c["within"] for c in checks),
        "turns_checked": len(checks),
        "checks": checks,
    }
