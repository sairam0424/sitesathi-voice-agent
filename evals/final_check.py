"""Is the final evaluation complete? Each missing part needs a recorded cut that names it.

    uv run python -m evals.final_check evals/results/final/summary.json \
        evals/results/final-stress/summary.json

Prints one line, `final complete: ...` with the counts when nothing is missing, otherwise
`final incomplete: ...` and the problems on stderr, and exits 1.
"""

import json
import sys
from collections.abc import Mapping
from pathlib import Path

ACCURACY_CONDS = ("clean", "snr15", "snr5", "snr0")
MIN_FULL_CALL_S = 600.0  # the 12-minute call counts as full from 10 minutes
MIN_CUT_CALL_S = 300.0  # a shortened call (the long_12min cut) from 5 minutes


def _n(cells: list[Mapping], **match: object) -> int:
    return sum(c["n"] for c in cells if all(c.get(k) == v for k, v in match.items()))


def _accuracy_n(cells: list[Mapping], **match: object) -> int:
    return sum(_n(cells, cond=cond, followup="yes", **match) for cond in ACCURACY_CONDS)


def _load(path: str) -> dict | None:
    file = Path(path)
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else None


def check(product_path: str, stress_path: str) -> tuple[int, str, list[str]]:
    """(exit code, the one-line report, the problems)."""
    product, stress = _load(product_path), _load(stress_path)
    problems = [f"missing summary {p}" for p, s in ((product_path, product), (stress_path, stress)) if s is None]
    if product is None or stress is None:
        return 1, "final incomplete: a summary is missing", problems

    cells = product["cells"]
    cuts = set(product.get("cuts", [])) | set(stress.get("cuts", []))
    counts = {
        "synthetic": _accuracy_n(cells, set="synthetic"),
        "holdout": _accuracy_n(cells, set="synthetic", subset="holdout"),
        "babble": _n(cells, cond="babble5"),
        "real": _n(cells, set="real"),
        "snr0": _n(cells, cond="snr0"),
    }
    barge = stress.get("barge", {}).get("n_graded", 0)
    long_call = stress.get("long_call", {})
    decline = product.get("decline", {})

    required = [
        ("synthetic", counts["synthetic"], None),
        ("holdout", counts["holdout"], None),
        ("babble", counts["babble"], "babble5"),
        ("real", counts["real"], "real"),
        ("snr0", counts["snr0"], "snr0"),
        ("decline", decline.get("n", 0), None),
        ("barge", barge, None),
    ]
    for name, count, excused_by in required:
        if count == 0 and (excused_by is None or excused_by not in cuts):
            problems.append(f"{name}: no trials" + (f" (and no {excused_by} cut recorded)" if excused_by else ""))

    completed = bool(long_call.get("completed"))
    if not completed:
        problems.append("long call: did not complete")
    else:
        floor = MIN_CUT_CALL_S if "long_12min" in cuts else MIN_FULL_CALL_S
        if long_call.get("duration_s", 0) < floor:
            problems.append(f"long call: the 12-minute call lasted {long_call.get('duration_s', 0):.0f} s, under {floor:.0f} s")

    status = "complete" if not problems else "incomplete"
    line = (
        f"final {status}: synthetic n={counts['synthetic']} holdout n={counts['holdout']} "
        f"babble n={counts['babble']} real n={counts['real']} decline n={decline.get('n', 0)} "
        f"commits_after_no={decline.get('commits_after_no', 0)} barge n={barge} long completed={completed}"
    )
    return (0 if not problems else 1), line, problems


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 2:
        print("usage: python -m evals.final_check PRODUCT_SUMMARY STRESS_SUMMARY", file=sys.stderr)
        return 2
    code, line, problems = check(args[0], args[1])
    print(line)
    for problem in problems:
        print(f"problem: {problem}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
