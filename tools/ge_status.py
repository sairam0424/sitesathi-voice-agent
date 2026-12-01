"""The Gemini Enterprise level record: what level is claimed, backed by which artefacts.

    uv run python -m tools.ge_status [--claim 0|1|2] [--artefact PATH ...] [--path PATH]

No flags reads and validates the record. `--claim 0` writes level 0 with its fixed wording.
`--claim 1` or `--claim 2` writes only if at least one `--artefact` is given and every
artefact exists; otherwise nothing is written and the exit code is 1. Levels 1 and 2 (a
deployment and a registration) are not part of this project's plan: until someone does that
work, a level that is not reached is documented as not done, never as a partial claim.
"""

import argparse
import json
import sys
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parents[1] / "evals" / "results" / "ge_level.json"
E0_WORDING = (
    "ADK 2.15.1 and gemini-3.8-live on the Gemini Developer API; the MCP server and text "
    "sibling run locally; nothing is deployed to Google Cloud or registered in the Gemini "
    "Enterprise app."
)
LEVEL_WORDING = {
    1: "A private Cloud Run deployment of the local server, with the artefacts listed.",
    2: "The text agent registered in the Gemini Enterprise app, with the artefacts listed.",
}


def check_record(path: str | Path) -> list[str]:
    """Problems with the record at `path`; an empty list means it is valid."""
    path = Path(path)
    if not path.exists():
        return [f"{path}: no level record"]
    record = json.loads(path.read_text(encoding="utf-8"))
    problems = [f"missing key {key}" for key in ("level", "artefacts", "wording") if key not in record]
    if problems:
        return problems
    if record["level"] not in (0, 1, 2):
        problems.append(f"level must be 0, 1 or 2, not {record['level']!r}")
    if record["level"] > 0 and not record["artefacts"]:
        problems.append("a level above 0 needs at least one artefact")
    problems += [f"artefact {a} does not exist" for a in record["artefacts"] if not Path(a).exists()]
    if record["level"] == 0 and record["wording"] != E0_WORDING:
        problems.append("level 0 must carry the level 0 wording")
    return problems


def write_record(level: int, artefacts: list[str], path: str | Path) -> None:
    wording = E0_WORDING if level == 0 else LEVEL_WORDING[level]
    record = {"level": level, "artefacts": list(artefacts), "wording": wording}
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tools.ge_status")
    parser.add_argument("--claim", type=int, choices=(0, 1, 2))
    parser.add_argument("--artefact", action="append", default=[])
    parser.add_argument("--path", default=str(DEFAULT_PATH))
    args = parser.parse_args(argv)

    if args.claim is None:
        if args.artefact:
            print("--artefact needs --claim", file=sys.stderr)
            return 2
        problems = check_record(args.path)
        for problem in problems:
            print(f"problem: {problem}", file=sys.stderr)
        return 1 if problems else 0

    if args.claim > 0:
        missing = [a for a in args.artefact if not Path(a).exists()]
        if not args.artefact or missing:
            print(f"level {args.claim} needs existing artefacts (missing: {missing or 'none given'})", file=sys.stderr)
            return 1
    write_record(args.claim, args.artefact if args.claim > 0 else [], args.path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
