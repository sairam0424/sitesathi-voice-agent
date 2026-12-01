"""Row summaries, the completeness check and the Markdown report for evaluation runs.

uv run python -m evals.report --check SUMMARY [--allow-pending] [--only S1,S2]
uv run python -m evals.report --render SUMMARY [SUMMARY ...] --out docs/spike-results.md
"""

import argparse
import json
import sys
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from gva.stats import summarize

PACING_SKIP_FRACTION = 0.10
SKIPPED_PREFIX = "SKIPPED: "
SECTIONS = ("spike", "product")
PRODUCT_KEYS = (
    "schema",
    "suite",
    "cuts",
    "audio_manifest_sha256",
    "fingerprint",
    "cells",
    "decline",
    "cost",
    "latency",
)
TABLE_COLUMNS = ("n", "success", "p50", "p95", "min", "max", "indicative")

# Other people's figures, kept apart from ours: different clips, languages and networks.
EXTERNAL_REFERENCES = (
    {
        "source": "kwindla/aiewf-eval, https://github.com/kwindla/aiewf-eval "
        "(Sept 2026, English only, 25 conversations per row, one maintainer)",
        "statistic": "median time to first speech, Gemini 3.8 Live (regular)",
        "value": "1,536",
        "unit": "ms",
    },
    {
        "source": "Artificial Analysis, https://artificialanalysis.ai/speech-to-speech",
        "statistic": "average time to first audio on a no-tool dataset",
        "value": "1.18",
        "unit": "s",
    },
)


def summarize_trials(
    trials: Sequence[Mapping],
    *,
    value: str = "eos_to_first_audio_ms",
    is_success: Callable[[Mapping], bool] | None = None,
) -> dict:
    """One summary row from the trial dicts of one row key.

    `value` names the numeric field to take p50, p95, min and max over. A row where
    more than 10% of the trials were badly paced is reported `SKIPPED: pacing`.
    """
    succeeded = is_success or (lambda trial: trial["outcome"] == "ok")
    n = len(trials)
    values = [t[value] for t in trials if t.get(value) is not None]
    metrics: dict = {}
    if values:
        stats = summarize(values)
        metrics = {
            key: stats[key] for key in ("p50", "p95", "min", "max", "indicative")
        }
        metrics["values_n"] = stats["n"]
    badly_paced = sum(1 for t in trials if not t.get("pacing_ok", True))
    too_many = n > 0 and badly_paced / n > PACING_SKIP_FRACTION
    return {
        "status": "SKIPPED: pacing" if too_many else "ok",
        "n": n,
        "success": sum(1 for t in trials if succeeded(t)),
        "metrics": metrics,
        "fingerprints": sorted(
            {t["fingerprint"] for t in trials if t.get("fingerprint")}
        ),
    }


def _matches(key: str, ids: Sequence[str]) -> bool:
    return any(key == i or key.startswith(i + ".") for i in ids)


def _has_numbers(row: Mapping) -> bool:
    if "trace" in row or "result" in row:
        return True
    metrics = row.get("metrics", {})
    return any(
        isinstance(v, (int, float)) and not isinstance(v, bool)
        for v in metrics.values()
    )


def _row_problems(key: str, row: Mapping, allow_pending: bool) -> list[str]:
    status = row.get("status")
    if status == "pending":
        return [] if allow_pending else [f"{key}: pending"]
    if status == "ok":
        return (
            []
            if _has_numbers(row)
            else [f"{key}: status ok but no numbers, trace or result"]
        )
    if isinstance(status, str) and status.startswith("SKIPPED"):
        has_reason = (
            status.startswith(SKIPPED_PREFIX) and status[len(SKIPPED_PREFIX) :].strip()
        )
        return [] if has_reason else [f"{key}: SKIPPED without a reason"]
    return [f"{key}: unknown status {status!r}"]


def _fingerprint_problems(events: Path, selected: Callable[[str], bool]) -> list[str]:
    if not events.exists():
        return []
    seen: dict[tuple[str, str], set[str]] = defaultdict(set)
    for line in events.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if item.get("type") == "trial" and selected(item["row"]):
            seen[(item["row"], item["cond"])].add(item.get("fingerprint", ""))
    return [
        f"{row} / {cond}: {len(prints)} different fingerprints (configuration drift)"
        for (row, cond), prints in seen.items()
        if len(prints) > 1
    ]


def _product_problems(summary: Mapping) -> list[str]:
    """A product summary needs every key, and each cell needs 0 < n and k <= n."""
    problems = [f"missing key {key}" for key in PRODUCT_KEYS if key not in summary]
    for cell in summary.get("cells", []):
        label = "/".join(
            str(cell.get(f)) for f in ("set", "subset", "cond", "lang", "followup")
        )
        if cell.get("n", 0) == 0:
            problems.append(f"{label}: n == 0")
        if cell.get("k", 0) > cell.get("n", 0):
            problems.append(f"{label}: k > n")
    return problems


def check(
    summary_path: str,
    allow_pending: bool = False,
    only: Sequence[str] | None = None,
    section: str = "spike",
) -> list[str]:
    """Problems that make a summary unfit to quote; an empty list means complete."""
    if section not in SECTIONS:
        raise ValueError(f"section must be one of {SECTIONS}")
    path = Path(summary_path)
    if section == "product":
        return _product_problems(json.loads(path.read_text(encoding="utf-8")))
    rows = json.loads(path.read_text(encoding="utf-8"))["rows"]
    selected = (lambda key: _matches(key, only)) if only else (lambda key: True)

    problems = []
    for wanted in only or ():
        if not any(_matches(key, [wanted]) for key in rows):
            problems.append(f"{wanted}: no such row in the summary")
    for key, row in rows.items():
        if selected(key):
            problems += _row_problems(key, row, allow_pending)
    return problems + _fingerprint_problems(path.parent / "events.jsonl", selected)


def _number(value: object) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        size = abs(value)
        if size >= 100:
            return f"{value:,.0f}"
        if size >= 10:
            return f"{value:.1f}"
        return f"{value:.2f}" if size >= 1 else f"{value:.4f}"
    return "" if value is None else str(value)


def _table(rows: Mapping[str, Mapping]) -> list[str]:
    lines = ["| row | " + " | ".join(TABLE_COLUMNS) + " |"]
    lines.append("| :--- | " + " | ".join("---:" for _ in TABLE_COLUMNS) + " |")
    for key, row in rows.items():
        metrics = row.get("metrics", {})
        cells = {**metrics, "n": row.get("n"), "success": row.get("success")}
        label = key if row.get("status") == "ok" else f"{key} ({row.get('status')})"
        lines.append(
            f"| {label} | "
            + " | ".join(_number(cells.get(c)) for c in TABLE_COLUMNS)
            + " |"
        )
    return lines


def _other_figures(rows: Mapping[str, Mapping]) -> list[str]:
    skip = set(TABLE_COLUMNS) | {"values_n"}
    lines = []
    for key, row in rows.items():
        extra = {k: v for k, v in row.get("metrics", {}).items() if k not in skip}
        if extra:
            lines.append(
                f"* `{key}`: "
                + ", ".join(f"{k} = {_number(v)}" for k, v in extra.items())
            )
    return lines


def render(summary_paths: Sequence[str]) -> str:
    """The Markdown report; the first line says the figures are directional."""
    directional = (
        "Directional figures from small samples on one machine and one network; "
        "they are not guarantees, and a p95 over fewer than 30 trials is marked indicative."
    )
    out = [directional, ""]
    for summary_path in summary_paths:
        summary = json.loads(Path(summary_path).read_text(encoding="utf-8"))
        out += [f"## {summary.get('suite', 'suite')} ({summary_path})", ""]
        measured = {k: v for k, v in summary["rows"].items() if v.get("status") != "pending"}
        not_run = [k for k, v in summary["rows"].items() if v.get("status") == "pending"]
        out += _table(measured) + [""]
        if not_run:
            out += ["Rows not run in this summary: " + ", ".join(not_run), ""]
        extra = _other_figures(measured)
        out += (["Other figures:", ""] + extra + [""]) if extra else []
    out += ["## Not ours: external references", ""]
    out += [
        "These are other people's figures under different conditions; do not compare them as like for like.",
        "",
    ]
    out += ["| source | statistic | value | unit |", "| :--- | :--- | ---: | :--- |"]
    out += [
        f"| {r['source']} | {r['statistic']} | {r['value']} | {r['unit']} |"
        for r in EXTERNAL_REFERENCES
    ]
    return "\n".join(out) + "\n"


def _print_product(summary: Mapping) -> None:
    cells = summary.get("cells", [])
    trials = sum(c.get("n", 0) for c in cells)
    successes = sum(c.get("k", 0) for c in cells)
    print(f"product cells={len(cells)} trials={trials} k={successes}")


def _print_rows(
    summary_path: str, only: Sequence[str] | None, section: str = "spike"
) -> None:
    summary = json.loads(Path(summary_path).read_text(encoding="utf-8"))
    if section == "product":
        _print_product(summary)
        return
    rows = summary["rows"]
    for key, row in rows.items():
        if only and not _matches(key, only):
            continue
        line = f"{key} success={row.get('success')}/{row.get('n')}"
        p50 = row.get("metrics", {}).get("p50")
        line += f" p50={_number(p50)}" if p50 is not None else ""
        line += "" if row.get("status") == "ok" else f" [{row.get('status')}]"
        print(line)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m evals.report")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", metavar="SUMMARY")
    mode.add_argument("--render", metavar="SUMMARY", nargs="+")
    parser.add_argument("--allow-pending", action="store_true")
    parser.add_argument("--only", help="comma-separated row ids")
    parser.add_argument("--section", choices=SECTIONS, default="spike")
    parser.add_argument("--out", help="Markdown file for --render")
    args = parser.parse_args(argv)
    only = [part for part in (args.only or "").split(",") if part] or None

    if args.render:
        if not args.out:
            parser.error("--render needs --out")
        Path(args.out).write_text(render(args.render), encoding="utf-8")
        return 0
    _print_rows(args.check, only, args.section)
    problems = check(args.check, args.allow_pending, only, args.section)
    for problem in problems:
        print(f"problem: {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
