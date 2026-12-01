"""Scan result and log files for strings shaped like a Google API key."""

import re
from pathlib import Path

KEY_PATTERN = re.compile(r"AIza[0-9A-Za-z_-]{35}")


def find_keys(root: Path) -> list[str]:
    """`path:line` for every line under `root` that holds a key-shaped string.

    The matched text is never returned or printed, so a hit cannot leak the key again.
    A missing root has nothing to scan.
    """
    if not root.exists():
        return []
    hits = []
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue  # a binary file
        hits += [
            f"{path}:{number}"
            for number, line in enumerate(text.splitlines(), start=1)
            if KEY_PATTERN.search(line)
        ]
    return hits
