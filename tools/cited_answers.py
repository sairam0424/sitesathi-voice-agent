"""Do questions get a cited answer? Put the nine general questions to the product agent.

    uv run python -m tools.cited_answers --out evals/results/cited-answers

The product evaluation only sends fault reports, so the "cited answer" feature was never measured.
Each question runs against a fresh server and database. A trial records whether the agent called
`search_knowledge` and whether a document id (MAN-, TKT- or RB-) appears in what it said. The
transcript match is a lower bound: an id spelled out in words is not found.
"""

import argparse
import asyncio
import json
import re
import sys
from pathlib import Path

from evals.arms.ws_arm import WsArm, spawn_server
from evals.suites import product
from evals.suites.common import clip_spec
from evals.trial import run_trial
from gva import config

QUESTIONS = tuple(f"G{n:02d}" for n in range(1, 10))
CITE = re.compile(r"(man\d\d|tkt\d{4}|rb\d\d)")
DIGIT_WORDS = {w: str(i) for i, w in enumerate(["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"])}


def classify(tool_names: list[str], said: str) -> dict:
    """Whether the agent searched, and whether its words contain a document id."""
    words = re.sub(r"\b(dash|point)\b", " ", said.lower())  # "MAN dash one point one" is MAN-1.1
    words = re.sub(r"\b(" + "|".join(DIGIT_WORDS) + r")\b", lambda m: DIGIT_WORDS[m.group(1)], words)
    compact = re.sub(r"[^a-z0-9]", "", words)
    return {"searched": "search_knowledge" in tool_names, "cited": bool(CITE.search(compact))}


def summarize(rows: list[dict]) -> dict:
    return {
        "n": len(rows),
        "searched": sum(r["searched"] for r in rows),
        "cited": sum(r["cited"] for r in rows),
        "searched_and_cited": sum(r["searched"] and r["cited"] for r in rows),
    }


async def ask(utt_id: str) -> dict:
    handle = await spawn_server(str(product.TEMPLATE_DB))
    try:
        spec = clip_spec("CITE", f"general/{utt_id}.wav", utt_id, 0, product.run_fingerprint(), arm_name="ws")
        result = await run_trial(lambda: WsArm(handle.url, handle.origin), spec)
    finally:
        await handle.stop()
    names = [c.name for c in result.tool_calls]
    said = result.metrics.get("said", "")
    return {"utt_id": utt_id, "tools": names, "said": said, "outcome": result.outcome, **classify(names, said)}


async def main_async(out: Path) -> int:
    product.ensure_template()
    rows = []
    for utt_id in QUESTIONS:
        row = await ask(utt_id)
        rows.append(row)
        print(f"{utt_id}: searched={row['searched']} cited={row['cited']} tools={row['tools']}", flush=True)
    out.mkdir(parents=True, exist_ok=True)
    summary = {"schema": 1, "suite": "cited_answers", "counts": summarize(rows), "trials": rows}
    (out / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    print(summary["counts"])
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tools.cited_answers")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    config.load_env()
    return asyncio.run(main_async(args.out))


if __name__ == "__main__":
    sys.exit(main())
