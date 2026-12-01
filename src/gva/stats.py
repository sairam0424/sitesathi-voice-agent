"""Small statistics helpers: nearest-rank percentiles and Wilson intervals."""

import math
from collections.abc import Sequence

INDICATIVE_BELOW_N = 30


def percentile_nearest_rank(xs: Sequence[float], p: float) -> float:
    """The k-th smallest value with k = ceil(p * n / 100)."""
    if len(xs) == 0:
        raise ValueError("percentile of an empty sequence")
    if not 0 < p <= 100:
        raise ValueError("p must be in (0, 100]")
    rank = math.ceil(round(p * len(xs) / 100, 9))
    return sorted(xs)[rank - 1]


def summarize(xs: Sequence[float]) -> dict:
    """n, p50, p95, min, max and whether the sample is too small to quote."""
    if len(xs) == 0:
        raise ValueError("cannot summarize an empty sequence")
    return {
        "n": len(xs),
        "p50": percentile_nearest_rank(xs, 50),
        "p95": percentile_nearest_rank(xs, 95),
        "min": min(xs),
        "max": max(xs),
        "indicative": len(xs) < INDICATIVE_BELOW_N,
    }


def wilson_interval(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """The Wilson score interval for k successes in n trials."""
    if n <= 0:
        raise ValueError("n must be positive")
    if not 0 <= k <= n:
        raise ValueError("k must be between 0 and n")
    p = k / n
    denominator = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denominator
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return max(0.0, centre - margin), min(1.0, centre + margin)
