"""Rules that turn Spike B measurements into decisions. All are directional: they say what
the measured numbers support, not what is true in general."""

import math
from collections.abc import Mapping, Sequence
from typing import Literal

TUNING_IDS = tuple(f"U{n:02d}" for n in range(1, 21))
# Clean synthetic rows that must succeed for a group to pass (constants table).
LANGUAGE_THRESHOLDS = {"hinglish": 6, "tanglish": 6, "hindi": 3, "tamil": 3, "english": 5}
CODE_MIXED = ("hinglish", "tanglish")  # the only groups that can be inconclusive
TWIN_PASS_FRACTION = 0.75  # "3 of 4", rounded up to a whole row count
NOISE_CLIP_PREFIXES = ("N", "C")


def choose_variant(rows: Sequence[Mapping], margin: int = 4) -> Literal["V1", "V2"]:
    """V2 wins only with at least `margin` more successes than V1 on U01 to U20; a variant
    with any setup failure is excluded; ties and smaller differences go to V1."""
    counts, excluded = {"V1": 0, "V2": 0}, set()
    for row in rows:
        if row["setup_failed"]:
            excluded.add(row["variant"])
        if row["utt_id"] in TUNING_IDS and row["task_success"]:
            counts[row["variant"]] += 1
    if excluded >= {"V1", "V2"}:
        raise ValueError("both variants failed to set up")
    if "V2" in excluded:
        return "V1"
    if "V1" in excluded:
        return "V2"
    return "V2" if counts["V2"] - counts["V1"] >= margin else "V1"


def _is_noise_clip(utt_id: str) -> bool:
    return utt_id[:1] in NOISE_CLIP_PREFIXES and utt_id[1:].isdigit()


def silent_rate(trials: Sequence) -> float:
    """Silent trials divided by speech-clip trials (noise and chatter clips excluded)."""
    speech = [t for t in trials if not _is_noise_clip(t.utt_id)]
    return sum(t.outcome == "silent" for t in speech) / len(speech) if speech else 0.0


def phantom_rate(trials: Sequence) -> float:
    """Phantom trials divided by noise-only plus chatter trials."""
    noise = [t for t in trials if _is_noise_clip(t.utt_id)]
    return sum(t.outcome == "phantom" for t in noise) / len(noise) if noise else 0.0


def language_verdict(rows: Sequence[Mapping]) -> dict[str, str]:
    """`pass`, `fail` or `inconclusive` for each language group present in the clean
    synthetic rows. Hinglish and Tanglish are `inconclusive` when the synthetic rows fail
    but at least 3 of 4 twin recordings (set `real`) succeed."""
    synthetic: dict[str, list[bool]] = {}
    real: dict[str, list[bool]] = {}
    for row in rows:
        if row["cond"] != "clean":
            continue
        bucket = synthetic if row["set"] == "synthetic" else real
        bucket.setdefault(row["lang"], []).append(bool(row["task_success"]))

    verdict = {}
    for lang, results in synthetic.items():
        if sum(results) >= LANGUAGE_THRESHOLDS[lang]:
            verdict[lang] = "pass"
            continue
        twins = real.get(lang, [])
        needed = math.ceil(TWIN_PASS_FRACTION * len(twins))
        recovered = lang in CODE_MIXED and twins and sum(twins) >= needed
        verdict[lang] = "inconclusive" if recovered else "fail"
    return verdict


NON_BLOCKING_GAIN_MS = 1000  # more audio while a tool is pending, to prefer NON_BLOCKING
HAAN_RESPONDS_BAR = 9  # of 10
PUSH_TO_TALK_BAR = 8  # of 10


def search_behavior(medians: Mapping[str, float | None], gain_ms: int = NON_BLOCKING_GAIN_MS) -> str:
    """NON_BLOCKING only if the model speaks at least `gain_ms` more while a slow tool is
    pending than under BLOCKING; otherwise (or with no baseline) BLOCKING."""
    blocking, non_blocking = medians.get("BLOCKING"), medians.get("NON_BLOCKING")
    if blocking is None or non_blocking is None:
        return "BLOCKING"
    return "NON_BLOCKING" if non_blocking - blocking >= gain_ms else "BLOCKING"


def adopt_vad_tuned(
    haan_tuned_responds: int | None, tuned_successes: int, default_successes: int
) -> bool:
    """Tuned voice-activity detection is adopted only if the tuned `haan` repeat was run and
    answered at least 9 of 10, and it beat the default on the same noisy rows."""
    if haan_tuned_responds is None or haan_tuned_responds < HAAN_RESPONDS_BAR:
        return False
    return tuned_successes > default_successes


def adopt_push_to_talk(successes: int, bar: int = PUSH_TO_TALK_BAR) -> bool:
    """Push-to-talk may be used in the demo if it succeeded on at least 8 of 10 rows."""
    return successes >= bar


def groups_within_one_row(rows: Sequence[Mapping]) -> list[str]:
    """Language groups whose clean synthetic successes are within one row of their threshold,
    on either side. Each is repeated once; the higher of the two runs drives the verdict, a bias
    toward passing that the report must state."""
    successes: dict[str, int] = {}
    for row in rows:
        if row["cond"] == "clean" and row["set"] == "synthetic":
            successes[row["lang"]] = successes.get(row["lang"], 0) + bool(row["task_success"])
    return sorted(
        lang for lang, k in successes.items() if abs(k - LANGUAGE_THRESHOLDS[lang]) <= 1
    )
