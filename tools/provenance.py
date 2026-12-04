"""Facts that make a saved probe result traceable: when it ran, on which commit, with which SDK."""

import subprocess
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def git_revision() -> str:
    """The checked-out commit, or "unknown" when git cannot say."""
    try:
        done = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
        )
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return done.stdout.strip() or "unknown"


def stamp(*packages: str) -> dict:
    """UTC time, git revision and the versions of the named installed packages."""
    return {
        "generated_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_revision": git_revision(),
        "versions": {name: metadata.version(name) for name in packages},
    }
