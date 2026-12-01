"""Scan the claim-bearing documents for wording the project must not use.

    uv run python -m tools.check_claims [--root PATH]

Prints one finding per line as `path:line: reason` and exits 1 if there are any.
Documents that state what is NOT claimed (limitations, decisions, registration notes)
are never scanned, so they may name the banned phrases.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

BANNED_PHRASES = (
    "inside Gemini Enterprise",
    "published to Gemini Enterprise",
    "Gemini Enterprise voice agent",
    "data residency",
    "Mumbai",
    "in-India processing",
    "real-world accuracy",
)
SCANNED_PATTERNS = (
    "docs/submission/*.md",
    "docs/linkedin-drafts.md",
    "docs/demo-script.md",
    "docs/architecture.md",
    "README.md",
)
PLACEHOLDER = re.compile(r"\{\{|\{%")
LINKEDIN_TAGS = ("#BuildwithGemini", "Google Cloud", "YourStory", "Hack2skill")
LINKEDIN_MAX_CHARS = 1500
_POST_HEADING = re.compile(r"^## (Post \d+)\s*$", re.MULTILINE)


def scanned_files(root: Path) -> list[Path]:
    found: list[Path] = []
    for pattern in SCANNED_PATTERNS:
        found += [
            p for p in sorted(root.glob(pattern)) if not p.name.endswith(".tmpl.md")
        ]
    return found


def _line_findings(root: Path, path: Path) -> list[str]:
    relative = path.relative_to(root)
    findings = []
    for number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        lowered = line.lower()
        findings += [
            f"{relative}:{number}: banned phrase '{phrase}'"
            for phrase in BANNED_PHRASES
            if phrase.lower() in lowered
        ]
        if PLACEHOLDER.search(line):
            findings.append(f"{relative}:{number}: unrendered placeholder")
    return findings


def _linkedin_findings(root: Path) -> list[str]:
    path = root / "docs" / "linkedin-drafts.md"
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    parts = _POST_HEADING.split(text)
    findings = []
    for index in range(1, len(parts), 2):
        name, body = parts[index], parts[index + 1].strip()
        line = text[: text.index(f"## {name}")].count("\n") + 1
        findings += [
            f"docs/linkedin-drafts.md:{line}: {name} is missing {tag}"
            for tag in LINKEDIN_TAGS
            if tag.lower() not in body.lower()
        ]
        if len(body) > LINKEDIN_MAX_CHARS:
            findings.append(
                f"docs/linkedin-drafts.md:{line}: {name} is {len(body)} characters, "
                f"over {LINKEDIN_MAX_CHARS:,}"
            )
    return findings


def denylist_terms(root: Path) -> list[str] | None:
    """The terms in `.denylist` (lower-cased), or None when the file is absent."""
    path = root / ".denylist"
    if not path.exists():
        return None
    lines = (line.strip() for line in path.read_text(encoding="utf-8").splitlines())
    return [line.lower() for line in lines if line and not line.startswith("#")]


def _tracked_files(root: Path) -> list[str] | None:
    run = subprocess.run(
        ["git", "-C", str(root), "ls-files"],
        capture_output=True,
        text=True,
        check=False,
    )
    return run.stdout.splitlines() if run.returncode == 0 else None


def denylist_hits(root: Path) -> list[str]:
    """`path:line: term` for each denylist term found in a tracked text file."""
    terms = denylist_terms(root)
    if not terms:
        return []
    tracked = _tracked_files(root)
    if tracked is None:
        return [f"{root}: not a git repository, the denylist could not be checked"]
    hits = []
    for name in tracked:
        if name == ".denylist":
            continue  # the list names its own terms
        try:
            text = (root / name).read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError):
            continue  # a binary or a file deleted in the working tree
        for number, line in enumerate(text.splitlines(), start=1):
            lowered = line.lower()
            hits += [f"{name}:{number}: {term}" for term in terms if term in lowered]
    return hits


def check(root: Path) -> list[str]:
    findings: list[str] = []
    for path in scanned_files(root):
        findings += _line_findings(root, path)
    return findings + _linkedin_findings(root) + denylist_hits(root)


def main(argv: list[str] | None = None) -> int:
    default_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(prog="python -m tools.check_claims")
    parser.add_argument("--root", type=Path, default=default_root)
    args = parser.parse_args(argv)

    if denylist_terms(args.root) is None:
        print("SKIPPED: no .denylist", file=sys.stderr)
    findings = check(args.root)
    for finding in findings:
        print(finding)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
