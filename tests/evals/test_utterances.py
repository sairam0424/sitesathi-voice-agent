import re
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
ROWS = yaml.safe_load((ROOT / "evals" / "utterances.yaml").read_text(encoding="utf-8"))

DEVANAGARI = re.compile(r"[ऀ-ॿ]")
TAMIL = re.compile(r"[஀-௿]")
FAULT_TYPES = {
    "low_pressure",
    "high_temperature",
    "vibration",
    "leak",
    "abnormal_noise",
    "trip",
}
KNOWN_TAGS = {"CH-1", "CH-2", "CH-3", "AHU-3", "AHU-7", "PMP-2"}
VOICES = {
    "hinglish": "Lekha",
    "hindi": "Lekha",
    "tanglish": "Vani",
    "tamil": "Vani",
    "english": "Rishi",
}
FOLLOWUPS = {
    "hinglish": "yes_hi",
    "hindi": "yes_hi",
    "tanglish": "yes_ta",
    "tamil": "yes_ta",
    "english": "yes_en",
}


def test_ids_unique():
    ids = [row["id"] for row in ROWS]
    assert len(ids) == len(set(ids))
    assert ids == [f"U{n:02d}" for n in range(1, 31)]


def test_category_counts():
    assert Counter(r["category"] for r in ROWS) == {
        "intent": 12,
        "number": 8,
        "correction": 6,
        "short": 4,
    }
    assert [r["id"] for r in ROWS if r["category"] == "short"] == [
        "U05",
        "U10",
        "U13",
        "U20",
    ]
    by_fault = Counter(r["fault_type"] for r in ROWS)
    assert set(by_fault) == FAULT_TYPES
    assert min(by_fault.values()) >= 2


def test_language_counts():
    assert Counter(r["lang"] for r in ROWS) == {
        "hinglish": 8,
        "tanglish": 8,
        "hindi": 4,
        "tamil": 4,
        "english": 6,
    }


def test_script_rules():
    for row in ROWS:
        text = row["text"]
        if row["lang"] in ("hindi", "hinglish"):
            assert DEVANAGARI.search(text), row["id"]
        if row["lang"] in ("tamil", "tanglish"):
            assert TAMIL.search(text), row["id"]
        if row["lang"] == "english":
            assert not DEVANAGARI.search(text) and not TAMIL.search(text), row["id"]


def test_every_row_has_spike_expectation():
    for row in ROWS:
        expected = row["spike_expected"]
        assert expected["asset_tag"] in KNOWN_TAGS, row["id"]
        assert expected["asset_tag"] in row["text"], row["id"]
        assert expected["priority"] in {"P1", "P2", "P3"}, row["id"]
        assert expected["fault_keywords"] and all(expected["fault_keywords"]), row["id"]
        assert row["product_expected"] is None, row["id"]


def test_holdout_composition():
    holdout = [r for r in ROWS if r["holdout"]]
    assert [r["id"] for r in holdout] == [f"U{n}" for n in range(21, 31)]
    assert Counter(r["lang"] for r in holdout) == {
        "hinglish": 3,
        "tanglish": 3,
        "hindi": 1,
        "tamil": 1,
        "english": 2,
    }


def test_twin_selection_rule():
    first = {"hinglish": 4, "tanglish": 4, "hindi": 2, "english": 2}
    expected_twins = set()
    for lang, count in first.items():
        ids = sorted(r["id"] for r in ROWS if r["lang"] == lang)
        expected_twins.update(ids[:count])
    assert {r["id"] for r in ROWS if r["twin"]} == expected_twins
    assert len(expected_twins) == 12


def test_lang_to_voice_mapping():
    for row in ROWS:
        assert row["voice"] == VOICES[row["lang"]], row["id"]
        assert row["followup"] == FOLLOWUPS[row["lang"]], row["id"]
