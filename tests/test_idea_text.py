"""The recorded idea text keeps the form's four sections and its character limits."""

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
IDEA = ROOT / "docs" / "submission" / "idea.md"
LIMITS = ROOT / "docs" / "form-limits.yaml"
SECTIONS = (
    "What is your idea about",
    "What problem are you trying to solve",
    "Technology stack",
    "Impact of your solution",
)
KEYS = (
    "what_is_your_idea_about",
    "what_problem_are_you_trying_to_solve",
    "technology_stack",
    "impact_of_your_solution",
)


def sections() -> dict[str, str]:
    parts = re.split(r"^## (.+)$", IDEA.read_text(encoding="utf-8"), flags=re.MULTILINE)
    return {parts[i].strip(): parts[i + 1].strip() for i in range(1, len(parts), 2)}


def test_four_h2_headings():
    assert tuple(sections()) == SECTIONS


def test_within_form_limits():
    limits = yaml.safe_load(LIMITS.read_text(encoding="utf-8"))
    body = sections()
    for heading, key in zip(SECTIONS, KEYS, strict=True):
        cap = limits["sections"][key]["max_chars"]
        if cap is not None:
            assert len(body[heading]) <= cap, f"{heading}: {len(body[heading])} > {cap}"
    total = limits["total_max_chars"]
    if total is not None:
        assert sum(len(text) for text in body.values()) <= total
