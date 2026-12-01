"""Check that the knowledge corpus is synthetic and that no denylist term is anywhere.

    uv run python -m tools.check_synthetic

Exit 2 without a `.denylist` holding at least one term (a safety check that cannot look
for anything is not a pass), 1 on a hit or an unmarked document, 0 otherwise.
"""

import re
import sys
from pathlib import Path

from tools.check_claims import denylist_hits, denylist_terms

ROOT = Path(__file__).resolve().parents[1]
CORPUS_DIR = ROOT / "src" / "gva" / "domain" / "corpus"
_SYNTHETIC = re.compile(r"^synthetic:\s*true\s*$", re.MULTILINE)


def _front_matter(text: str) -> str:
    parts = text.split("---\n", 2)
    return parts[1] if len(parts) == 3 else ""


def _corpus_hits(corpus_dir: Path, terms: list[str]) -> list[str]:
    hits = []
    for doc in sorted(corpus_dir.glob("*.md")):
        for number, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), start=1):
            hits += [f"{doc.name}:{number}: {t}" for t in terms if t in line.lower()]
    return hits


def run(root: Path, corpus_dir: Path) -> tuple[int, str]:
    """(exit code, one summary line)."""
    terms = denylist_terms(root)
    if not terms:
        return 2, "no .denylist with at least one term: create it (one name per line)"

    docs = sorted(corpus_dir.glob("*.md"))
    synthetic = sum(
        bool(_SYNTHETIC.search(_front_matter(d.read_text(encoding="utf-8")))) for d in docs
    )
    hits = sorted(set(denylist_hits(root)) | set(_corpus_hits(corpus_dir, terms)))
    line = f"corpus_docs={len(docs)} synthetic={synthetic} denylist_hits={len(hits)}"
    failed = synthetic != len(docs) or hits
    return (1 if failed else 0), line


def main() -> int:
    code, line = run(ROOT, CORPUS_DIR)
    print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
