"""No API-key-shaped string may sit in the committed results or the server logs."""

from pathlib import Path

from evals.hygiene import KEY_PATTERN, find_keys

ROOT = Path(__file__).resolve().parents[2]


def planted_key() -> str:
    # Assembled at runtime so this file itself never contains a key-shaped literal.
    return "AI" + "za" + "A1_-" * 8 + "xyz"[:3]  # 4 + 32 + 3 = 39 characters


def test_scan_for_keys_detects_planted_key(tmp_path):
    key = planted_key()
    assert len(key) == 39 and KEY_PATTERN.fullmatch(key)

    (tmp_path / "clean.json").write_text('{"note": "nothing here"}', encoding="utf-8")
    nested = tmp_path / "deep" / "events.jsonl"
    nested.parent.mkdir()
    nested.write_text('{"x": 1}\n{"leak": "' + key + '"}\n', encoding="utf-8")

    hits = find_keys(tmp_path)
    assert hits == [f"{nested}:2"]  # file and line, never the matched text
    assert key not in " ".join(hits)


def test_results_contain_no_key_pattern():
    # T13 adds the requirement that evals/results/final exists; until then this scans what is there.
    hits = find_keys(ROOT / "evals" / "results") + find_keys(ROOT / "data" / "logs")
    assert hits == []
