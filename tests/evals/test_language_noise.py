"""The Spike B decision rules: variant choice, silent and phantom rates, language verdicts."""

from types import SimpleNamespace

import pytest

from evals.decisions import choose_variant, language_verdict, phantom_rate, silent_rate


def variant_rows(variant, successes, failed=False):
    return [
        {"variant": variant, "utt_id": f"U{n:02d}", "task_success": n <= successes, "setup_failed": failed}
        for n in range(1, 21)
    ]


def test_choose_variant_ties_to_V1():
    assert choose_variant(variant_rows("V1", 12) + variant_rows("V2", 12)) == "V1"
    assert choose_variant(variant_rows("V1", 12) + variant_rows("V2", 15)) == "V1"  # only 3 more
    assert choose_variant(variant_rows("V1", 15) + variant_rows("V2", 9)) == "V1"


def test_choose_variant_requires_margin_of_4():
    assert choose_variant(variant_rows("V1", 10) + variant_rows("V2", 14)) == "V2"
    assert choose_variant(variant_rows("V1", 10) + variant_rows("V2", 20), margin=11) == "V1"
    # A variant that failed to set up even once is out, however well its other rows did.
    assert choose_variant(variant_rows("V1", 2) + variant_rows("V2", 20, failed=True)) == "V1"
    assert choose_variant(variant_rows("V1", 2, failed=True) + variant_rows("V2", 3)) == "V2"
    with pytest.raises(ValueError):
        choose_variant(variant_rows("V1", 5, failed=True) + variant_rows("V2", 5, failed=True))


def trial(utt_id, outcome):
    return SimpleNamespace(utt_id=utt_id, outcome=outcome)


def test_silent_rate_definition():
    trials = [trial("U01", "ok"), trial("U02", "silent"), trial("U03", "ok"), trial("U04", "silent")]
    trials += [trial("N01", "phantom"), trial("C01", "ok")]  # noise clips are not in the denominator
    assert silent_rate(trials) == 0.5
    assert silent_rate([trial("N01", "ok")]) == 0.0  # no speech trials at all


def test_phantom_rate_counts_only_noise_clips():
    trials = [trial("N01", "phantom"), trial("N02", "ok"), trial("C01", "phantom"), trial("C02", "ok")]
    trials += [trial("U01", "silent"), trial("U02", "ok")]  # speech trials do not count
    assert phantom_rate(trials) == 0.5
    assert phantom_rate([trial("U01", "ok")]) == 0.0


def rows(lang, successes, total, set_name="synthetic"):
    return [
        {"lang": lang, "set": set_name, "cond": "clean", "utt_id": f"{lang}{n}", "task_success": n < successes}
        for n in range(total)
    ]


def test_language_verdict_per_group():
    everything = (
        rows("hinglish", 6, 8)  # exactly the threshold passes
        + rows("tanglish", 5, 8)  # one short, and no recordings: fail
        + rows("hindi", 3, 4)
        + rows("tamil", 2, 4)
        + rows("english", 5, 6)
    )
    verdict = language_verdict(everything)
    assert verdict == {
        "hinglish": "pass",
        "tanglish": "fail",
        "hindi": "pass",
        "tamil": "fail",
        "english": "pass",
    }

    # Synthetic audio fails, but 3 of the 4 twin recordings pass: inconclusive, for the
    # code-mixed groups only.
    mixed = (
        rows("tanglish", 4, 8)
        + rows("tanglish", 3, 4, set_name="real")
        + rows("tamil", 1, 4)
        + rows("tamil", 4, 4, set_name="real")
    )
    verdict = language_verdict(mixed)
    assert verdict["tanglish"] == "inconclusive"
    assert verdict["tamil"] == "fail"  # Tamil can only pass or fail

    two_of_four = rows("hinglish", 3, 8) + rows("hinglish", 2, 4, set_name="real")
    assert language_verdict(two_of_four)["hinglish"] == "fail"

    # Other noise conditions never count towards the clean threshold.
    noisy = [{**row, "cond": "snr5"} for row in rows("hinglish", 8, 8)]
    assert language_verdict(noisy) == {}
