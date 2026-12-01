"""Repository hygiene checks: secrets, pins, hook and test markers (T1)."""

import os
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Assembled at runtime so the secret scanner does not mistake the placeholder
# line for a credential assignment.
PLACEHOLDER_LINE = "GEMINI_" + "API_KEY" + "="

PATTERN_SOURCES = (
    "GoogleCloudPlatform/generative-ai",
    "google/adk-recipes",
    "google/adk-python",
    "googleapis/python-genai",
    "google/adk-docs",
)


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=False
    )


def _pyproject() -> dict:
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def test_env_is_gitignored():
    assert _git("check-ignore", "-q", ".env").returncode == 0


def test_real_audio_dir_is_gitignored():
    assert _git("check-ignore", "-q", "evals/audio/real/U01.wav").returncode == 0


def test_env_example_has_only_placeholders():
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert text.strip() == PLACEHOLDER_LINE


def test_python_is_3_12():
    assert sys.version_info[:2] == (3, 12)


def test_pins():
    deps = _pyproject()["project"]["dependencies"]
    assert "google-adk==2.15.1" in deps
    genai = [d for d in deps if d.startswith("google-genai")]
    assert len(genai) == 1
    assert ">=2.34" in genai[0] and "<3" in genai[0]
    assert "mcp<2" in deps


def test_third_party_lists_pattern_sources():
    text = (ROOT / "THIRD_PARTY.md").read_text(encoding="utf-8")
    for source in PATTERN_SOURCES:
        assert source in text, source


def test_live_tests_deselected_by_default():
    options = _pyproject()["tool"]["pytest"]["ini_options"]
    assert "not live" in options["addopts"]


def test_precommit_hook_is_executable_and_wired():
    hook = ROOT / ".githooks" / "pre-commit"
    assert hook.is_file()
    assert os.access(hook, os.X_OK)
    assert hook.read_text(encoding="utf-8").splitlines()[0] == "#!/bin/sh"
    assert _git("config", "core.hooksPath").stdout.strip() == ".githooks"


def test_live_and_e2e_tests_carry_live_marker():
    skipped = {"conftest.py", "__init__.py"}
    for folder in ("live_api", "e2e"):
        for path in (ROOT / "tests" / folder).rglob("*.py"):
            if path.name in skipped:
                continue
            assert "pytestmark = pytest.mark.live" in path.read_text(
                encoding="utf-8"
            ), str(path)
