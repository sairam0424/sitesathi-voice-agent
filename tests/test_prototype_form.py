"""The prototype-form texts in form-mapping.md keep the form's fields and character limits."""

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
FORM = ROOT / "docs" / "submission" / "form-mapping.md"
LIMITS = ROOT / "docs" / "form-limits.yaml"
FIELDS = (
    "Prototype Brief",
    "Working prototype link",
    "GitHub public repository link",
    "Demo video link",
    "Share your build journey",
)
KEYS = (
    "prototype_brief",
    "working_prototype_link",
    "github_public_repository_link",
    "demo_video_link",
    "share_your_build_journey",
)


def field_texts() -> dict[str, str]:
    """Heading -> the text inside the first ``` fence under a '### <field>' heading."""
    text = FORM.read_text(encoding="utf-8")
    found: dict[str, str] = {}
    pattern = re.compile(r"^### ([^\n]+)\n(?:[^\n]*\n)*?```\n(.*?)\n```", re.MULTILINE | re.DOTALL)
    for match in pattern.finditer(text):
        found.setdefault(match.group(1).strip(), match.group(2).strip())
    return found


def test_every_form_field_has_a_paste_ready_text():
    found = field_texts()
    for name in FIELDS:
        assert name in found, f"missing field: {name}"
        assert found[name], f"empty field: {name}"


def test_within_form_limits():
    limits = yaml.safe_load(LIMITS.read_text(encoding="utf-8"))["prototype_form"]
    found = field_texts()
    for name, key in zip(FIELDS, KEYS, strict=True):
        cap = limits[key]["max_chars"]
        assert len(found[name]) <= cap, f"{name}: {len(found[name])} > {cap}"


def test_brief_states_what_is_not_done():
    brief = field_texts()["Prototype Brief"]
    assert "nothing deployed" in brief
    assert "Tanglish" not in brief
