"""Command line for the evaluation harness.

    uv run python -m evals.run trial --arm adk --utt U01 --cond clean --n 1
    uv run python -m evals.run suite --suite spike_a --out evals/results/spikeA

Suites are modules under evals/suites/. Each exposes `add_arguments(parser)` for its
own flags and `async run(args) -> int`; this file imports the named suite lazily, so a
new suite file never changes this one.
"""

import argparse
import asyncio
import importlib
import json
import sys

from evals import corpus
from evals.profiles import VARIANTS
from evals.stub_tools import StubBackend
from evals.trial import fingerprint, result_to_dict, run_trial
from gva import config
from gva.agent import build_voice_agent, wrap_tools
from gva.live.bridge import AdkArm, warm_up

CUT_NAMES = ("babble5", "real", "ptt", "snr0", "long_12min")


def _add_common_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--out", required=True, help="results directory")
    parser.add_argument("--resume", help="an existing events.jsonl to continue")
    parser.add_argument(
        "--cut",
        action="append",
        default=[],
        choices=CUT_NAMES,
        help="record a cut (repeatable)",
    )


async def _warmed(work):
    """Warm the live path once per process, then run `work` (a coroutine)."""
    settings, instruction = VARIANTS["V1"]
    tools = wrap_tools(StubBackend().tools(), settings.search_behavior)
    await warm_up(build_voice_agent(tools, instruction), settings)
    return await work


async def _run_single_trials(args: argparse.Namespace) -> int:
    rows = {row["id"]: row for row in corpus.load_utterances()}
    if args.utt not in rows:
        print(f"unknown utterance {args.utt}", file=sys.stderr)
        return 2
    if args.arm != "adk":
        print("the ws arm is implemented in T10", file=sys.stderr)
        return 2

    settings, instruction = VARIANTS["V1"]
    all_ok = True
    for rep in range(args.n):
        backend = StubBackend()
        tools = wrap_tools(backend.tools(), settings.search_behavior)
        agent = build_voice_agent(tools, instruction)
        spec = corpus.utterance_spec(
            rows[args.utt],
            args.cond,
            row_key="TRIAL",
            rep=rep,
            fingerprint=fingerprint(
                settings,
                instruction,
                ["log_fault"],
                {"log_fault": ["asset_tag", "fault_summary_en", "priority"]},
            ),
            snapshot=backend.snapshot,
        )
        result = await run_trial(lambda a=agent: AdkArm(a, settings), spec)
        print(json.dumps(result_to_dict(result), default=str, ensure_ascii=False))
        all_ok &= result.outcome == "ok" and result.eos_to_first_audio_ms is not None
    return 0 if all_ok else 1


def main(argv: list[str] | None = None) -> int:
    config.load_env()
    parser = argparse.ArgumentParser(prog="python -m evals.run")
    sub = parser.add_subparsers(dest="command", required=True)

    trial = sub.add_parser(
        "trial", help="run one utterance a few times and print the results"
    )
    trial.add_argument("--arm", choices=("adk", "ws"), default="adk")
    trial.add_argument("--utt", required=True)
    trial.add_argument("--cond", choices=corpus.CONDITIONS, default="clean")
    trial.add_argument("--n", type=int, default=1)

    suite = sub.add_parser("suite", add_help=False, help="run a named suite")
    suite.add_argument("--suite", required=True)

    args, rest = parser.parse_known_args(argv)
    if args.command == "trial":
        if rest:
            parser.error(f"unrecognized arguments: {' '.join(rest)}")
        return asyncio.run(_warmed(_run_single_trials(args)))

    module = importlib.import_module(f"evals.suites.{args.suite}")
    suite_parser = argparse.ArgumentParser(
        prog=f"python -m evals.run suite --suite {args.suite}"
    )
    _add_common_flags(suite_parser)
    module.add_arguments(suite_parser)
    suite_args = suite_parser.parse_args(rest)
    suite_args.suite = args.suite
    return asyncio.run(_warmed(module.run(suite_args)))


if __name__ == "__main__":
    sys.exit(main())
