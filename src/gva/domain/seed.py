"""Build the synthetic CMMS database: assets, knowledge documents and empty work tables.

    uv run python -m gva.domain.seed --db data/demo.db [--reset]

Everything here is invented for the project; no document comes from any employer or client.
"""

import argparse
import sqlite3
import sys
from pathlib import Path

DOMAIN_DIR = Path(__file__).resolve().parent
CORPUS_DIR = DOMAIN_DIR / "corpus"
SCHEMA_PATH = DOMAIN_DIR / "schema.sql"

ASSETS = (
    ("CH-1", "Chiller 1", "CH"),
    ("CH-2", "Chiller 2", "CH"),
    ("CH-3", "Chiller 3", "CH"),
    ("AHU-3", "Air handler 3", "AHU"),
    ("AHU-7", "Air handler 7", "AHU"),
    ("PMP-2", "Chilled water pump 2", "PMP"),
    ("PMP-4", "Condenser water pump 4", "PMP"),
    ("CT-1", "Cooling tower 1", "CT"),
)
KINDS = {"MAN": "manual", "TKT": "ticket", "RB": "runbook"}


def parse_document(path: Path) -> dict:
    """Read one corpus file: front matter, a '# title' line, then the body."""
    _, head, rest = path.read_text(encoding="utf-8").split("---\n", 2)
    fields = {}
    for line in head.strip().splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    title_line, _, body = rest.strip().partition("\n")
    cite = fields["cite"]
    return {
        "cite": cite,
        "kind": KINDS[cite.split("-")[0]],
        "title": title_line.removeprefix("# ").strip(),
        "body": body.strip(),
        "family": fields["family"],
        "fault_type": fields["fault_type"],
        "synthetic": fields.get("synthetic") == "true",
    }


def load_corpus() -> list[dict]:
    return [parse_document(p) for p in sorted(CORPUS_DIR.glob("*.md"))]


def build(db_path: str, reset: bool = False) -> None:
    """Create the database. An existing file is an error unless `reset` is set."""
    path = Path(db_path)
    if path.exists():
        if not reset:
            raise FileExistsError(f"{db_path} exists; pass --reset to rebuild it")
        path.unlink()
    path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(path)
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        conn.executemany("INSERT INTO assets VALUES (?, ?, ?)", ASSETS)
        for doc in load_corpus():
            conn.execute(
                "INSERT INTO kb_docs VALUES (?, ?, ?, ?, ?, ?)",
                (doc["cite"], doc["kind"], doc["title"], doc["body"], doc["family"], doc["fault_type"]),
            )
            conn.execute(
                "INSERT INTO kb_fts (cite, title, body) VALUES (?, ?, ?)",
                (doc["cite"], doc["title"], doc["body"]),
            )
        conn.commit()
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m gva.domain.seed")
    parser.add_argument("--db", required=True)
    parser.add_argument("--reset", action="store_true")
    args = parser.parse_args(argv)
    try:
        build(args.db, reset=args.reset)
    except FileExistsError as exc:
        print(exc, file=sys.stderr)
        return 1
    print(f"seeded {args.db}: {len(ASSETS)} assets, {len(load_corpus())} documents")
    return 0


if __name__ == "__main__":
    sys.exit(main())
