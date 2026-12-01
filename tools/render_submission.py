"""Render the submission text from measured summaries, refusing anything that is missing.

    uv run python -m tools.render_submission TEMPLATE --summary PRODUCT_SUMMARY
        --stress STRESS_SUMMARY --assumptions PATH --ge-level PATH --out PATH

The template is Jinja2 with StrictUndefined: a variable that does not exist raises. A value
that exists but is null (for example a human cost the owner has not filled in) raises
RenderError the moment it would be printed, so a figure that was never measured or supplied
cannot slip into the text.
"""

import argparse
import json
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import jinja2
import yaml

from gva import config
from gva.economics import human_cost_per_call_usd, unit_economics
from gva.stats import wilson_interval

MIN_TRIALS_FOR_INTERVAL = 8
CONTAINMENTS = (0.3, 0.5, 0.7, 0.9)
HUMAN_RATES = ("low", "mid", "high")


class RenderError(ValueError):
    """A null value reached the rendered output."""


def acc(cell: Mapping) -> str:
    """'8 of 10 (95% CI 0.49 to 0.94; synthetic TTS audio, n=10)', or counts only for n < 8."""
    k, n = cell["k"], cell["n"]
    label = "real voice" if cell["set"] == "real" else "synthetic TTS audio"
    if n < MIN_TRIALS_FOR_INTERVAL:
        return f"{k} of {n} ({label}, n={n}; no interval shown)"
    low, high = wilson_interval(k, n)
    return f"{k} of {n} (95% CI {low:.2f} to {high:.2f}; {label}, n={n})"


def build_economics(product: Mapping, assumptions: Mapping) -> dict:
    """bound (lo, hi) -> human rate (low, mid, high) -> containment ('0.3' ...) -> figures.
    A leaf is None when the human cost cannot be computed because an assumption is null."""
    cost = product["cost"]
    minutes = cost["median_call_minutes"]
    usd_inr = assumptions.get("usd_inr")
    rates = assumptions.get("human_cost_per_min_inr") or {}
    table: dict[str, dict] = {}
    for bound, ai in (("lo", cost["median_wo_cost_lo_usd"]), ("hi", cost["median_wo_cost_hi_usd"])):
        table[bound] = {}
        for name in HUMAN_RATES:
            rate = rates.get(name)
            human = None if rate is None or usd_inr is None else human_cost_per_call_usd(rate, minutes, usd_inr)
            table[bound][name] = {
                str(r): (None if human is None else unit_economics(ai, human, r)) for r in CONTAINMENTS
            }
    return table


def _finalize(value: Any) -> Any:
    if value is None:
        raise RenderError("a null value reached the output")
    return value


def render_template(
    template: str,
    *,
    product: Mapping,
    stress: Mapping,
    assumptions: Mapping,
    ge_level: Mapping,
    prices_as_of: str,
) -> str:
    env = jinja2.Environment(
        undefined=jinja2.StrictUndefined, finalize=_finalize, keep_trailing_newline=True
    )
    env.globals.update(wilson=wilson_interval, acc=acc)
    return env.from_string(template).render(
        m={"product": product, "stress": stress},
        a=assumptions,
        g=ge_level,
        econ=build_economics(product, assumptions),
        prices_as_of=prices_as_of,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tools.render_submission")
    parser.add_argument("template")
    parser.add_argument("--summary", required=True)
    parser.add_argument("--stress", required=True)
    parser.add_argument("--assumptions", required=True)
    parser.add_argument("--ge-level", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)

    try:
        text = render_template(
            Path(args.template).read_text(encoding="utf-8"),
            product=json.loads(Path(args.summary).read_text(encoding="utf-8")),
            stress=json.loads(Path(args.stress).read_text(encoding="utf-8")),
            assumptions=yaml.safe_load(Path(args.assumptions).read_text(encoding="utf-8")),
            ge_level=json.loads(Path(args.ge_level).read_text(encoding="utf-8")),
            prices_as_of=config.PRICES_AS_OF,
        )
    except (RenderError, jinja2.UndefinedError, FileNotFoundError, KeyError) as exc:
        print(f"render failed: {exc}", file=sys.stderr)
        return 1
    Path(args.out).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
