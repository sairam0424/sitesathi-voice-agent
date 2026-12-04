"""Run the text sibling's two-turn exchange on a named model and save what happened.

    uv run python -m tools.text_agent_probe --model gemini-3.6-flash --out evals/results/text-agent-probe

The committed live test uses `TEXT_MODEL` (gemini-3.8-flash), which has answered 503 UNAVAILABLE on
every attempt. This probe runs the same two turns against another model without changing the code:
it overrides the module constant for this process only, in a throwaway database. It calls the live
text model, so it needs the key in `.env` and uses free-tier quota.
"""

import argparse
import asyncio
import json
import sys
import tempfile
from pathlib import Path

from gva import config, text_agent
from gva.domain import seed, store
from gva.live.bridge import UPSTREAM_ERRORS
from tools import provenance

FAULT_REPORT = "CH-2 has a low pressure alarm, priority P2. Please raise a work order."
TURN_TIMEOUT_S = 120.0


def evaluate(rows: list[dict], first_reply: str | None) -> bool:
    """What the committed live test asserts: a first reply, then one saved CH-2 P2 work order."""
    return (
        bool(first_reply)
        and len(rows) == 1
        and rows[0]["asset_tag"] == "CH-2"
        and rows[0]["priority"] == "P2"
    )


async def run_probe(model: str) -> dict:
    original = text_agent.TEXT_MODEL
    text_agent.TEXT_MODEL = model
    result: dict = {
        "schema": 1,
        "suite": "text_agent_probe",
        "model": model,
        "model_used": None,
        "first_reply": None,
        "second_reply": None,
        "rows": [],
        "error": None,
    }
    try:
        with tempfile.TemporaryDirectory(prefix="text-probe-") as tmp:
            db = str(Path(tmp) / "probe.db")
            seed.build(db)
            sibling = text_agent.build_text_agent(db)
            result["model_used"] = sibling.agent.model
            try:
                result["first_reply"] = await asyncio.wait_for(
                    text_agent.run_text_turn(sibling, FAULT_REPORT), TURN_TIMEOUT_S
                )
                result["second_reply"] = await asyncio.wait_for(
                    text_agent.run_text_turn(sibling, "yes"), TURN_TIMEOUT_S
                )
                result["rows"] = store.snapshot(sibling.conn)["work_orders"]
            except UPSTREAM_ERRORS as exc:  # recorded, not hidden: the probe says what happened
                result["error"] = f"{type(exc).__name__}: {str(exc)[:300]}"
            finally:
                sibling.conn.close()
    finally:
        text_agent.TEXT_MODEL = original
    result["passed"] = result["error"] is None and evaluate(result["rows"], result["first_reply"])
    result.update(provenance.stamp("google-adk", "google-genai"))
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tools.text_agent_probe")
    parser.add_argument("--model", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    config.load_env()  # the key comes from the git-ignored .env and is never printed
    summary = asyncio.run(run_probe(args.model))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=str) + "\n",
        encoding="utf-8",
    )
    print(
        "text agent probe:",
        args.model,
        "passed" if summary["passed"] else f"FAILED {summary['error']}",
    )
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
