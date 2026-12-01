"""The claims checker: banned phrases, placeholders, LinkedIn rules and the denylist."""

import subprocess
from pathlib import Path

from tools import check_claims

TAGS = "#BuildwithGemini Google Cloud YourStory Hack2skill"


def write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_banned_phrase_in_claim_docs(tmp_path):
    write(tmp_path, "README.md", "Fine line.\nRuns INSIDE Gemini Enterprise today.\n")
    write(tmp_path, "docs/limitations.md", "Not inside Gemini Enterprise; no data residency.\n")
    write(tmp_path, "docs/submission/draft.tmpl.md", "Gemini Enterprise voice agent\n")

    findings = check_claims.check(tmp_path)

    assert len(findings) == 1  # limitations.md and *.tmpl.md are never scanned
    assert findings[0].startswith("README.md:2:")
    assert "inside Gemini Enterprise" in findings[0]


def test_unrendered_placeholder_detected(tmp_path):
    write(tmp_path, "docs/demo-script.md", "Say {{ first_line }} then\n{% if x %}more{% endif %}\n")
    findings = check_claims.check(tmp_path)
    assert [f.split(":")[1] for f in findings] == ["1", "2"]
    assert all("placeholder" in f for f in findings)


def test_linkedin_required_tags_and_length(tmp_path):
    posts = (
        "# Drafts\n\n## Post 1\nA short post with no tags at all, only Google Cloud.\n\n"
        f"## Post 2\n{'x' * 1600} {TAGS}\n\n"
        f"## Post 3\nA fine post. {TAGS}\n"
    )
    write(tmp_path, "docs/linkedin-drafts.md", posts)

    findings = check_claims.check(tmp_path)

    assert any("Post 1" in f and "#BuildwithGemini" in f for f in findings)
    assert any("Post 1" in f and "YourStory" in f for f in findings)
    assert any("Post 2" in f and "1,500" in f for f in findings)
    assert not any("Post 3" in f for f in findings)


def init_repo(root: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)


def test_denylist_terms_absent_when_file_present(tmp_path):
    write(tmp_path, "notes.md", "A line mentioning AcmeCorp by name.\nA clean line.\n")
    write(tmp_path, ".denylist", "# employer names\nacmecorp\n\n")
    init_repo(tmp_path)

    hits = check_claims.denylist_hits(tmp_path)
    assert hits == ["notes.md:1: acmecorp"]
    assert any(h in check_claims.check(tmp_path) for h in hits)

    write(tmp_path, "notes.md", "Nothing to see.\n")
    assert check_claims.denylist_hits(tmp_path) == []


def test_missing_denylist_is_skipped_not_a_finding(tmp_path):
    write(tmp_path, "notes.md", "Anything at all.\n")
    init_repo(tmp_path)
    assert check_claims.denylist_terms(tmp_path) is None
    assert check_claims.denylist_hits(tmp_path) == []
    assert check_claims.check(tmp_path) == []
