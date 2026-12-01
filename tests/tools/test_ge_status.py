"""The Gemini Enterprise level record: a claim above level 0 needs artefacts that exist."""

import json

from tools import ge_status

E0_WORDING = (
    "ADK 2.15.1 and gemini-3.8-live on the Gemini Developer API; the MCP server and text "
    "sibling run locally; nothing is deployed to Google Cloud or registered in the Gemini "
    "Enterprise app."
)


def test_level_claim_requires_artefacts(tmp_path):
    record = tmp_path / "ge_level.json"

    assert ge_status.main(["--claim", "1", "--path", str(record)]) == 1  # no artefact given
    assert not record.exists()

    missing = tmp_path / "no-such-file.txt"
    assert ge_status.main(["--claim", "2", "--artefact", str(missing), "--path", str(record)]) == 1
    assert not record.exists()

    proof = tmp_path / "deployment.txt"
    proof.write_text("evidence", encoding="utf-8")
    assert ge_status.main(["--claim", "1", "--artefact", str(proof), "--path", str(record)]) == 0
    saved = json.loads(record.read_text(encoding="utf-8"))
    assert saved["level"] == 1 and saved["artefacts"] == [str(proof)]
    assert ge_status.check_record(record) == []

    assert ge_status.main(["--artefact", str(proof), "--path", str(record)]) == 2  # no --claim


def test_level0_needs_no_artefacts_and_stores_wording(tmp_path):
    record = tmp_path / "ge_level.json"
    assert ge_status.main(["--claim", "0", "--path", str(record)]) == 0

    saved = json.loads(record.read_text(encoding="utf-8"))
    assert saved == {"level": 0, "artefacts": [], "wording": E0_WORDING}
    assert ge_status.main(["--path", str(record)]) == 0  # reading it back validates it

    record.write_text(json.dumps({"level": 1, "artefacts": [], "wording": "x"}), encoding="utf-8")
    problems = ge_status.check_record(record)
    assert problems and any("artefact" in p for p in problems)
    assert ge_status.main(["--path", str(record)]) == 1
