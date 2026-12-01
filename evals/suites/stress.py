"""Stress runs against the real server: barge-in during a commit, a long call, a metered call.

    uv run python -m evals.run suite --suite stress --mode barge --out DIR
    uv run python -m evals.run suite --suite stress --mode long_call --out DIR
    uv run python -m evals.run suite --suite stress --mode metered --out DIR

The point of `barge` is the safety claim: if the technician speaks inside the short grace
window after the model calls commit_work_order, the write must be cancelled, never saved. It
is graded from the ordered commit results and from the database invariants, not from speech.
"""

import argparse
import asyncio
from collections.abc import Sequence
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

from evals import corpus
from evals.arms.ws_arm import WsArm, spawn_server
from evals.call_runner import (
    OUTPUT_BYTES_PER_S,
    collapse_turn_usage,
    load_call,
    run_call,
)
from evals.runlog import RunLog
from evals.scoring import check_invariants
from evals.suites import product
from evals.suites.common import Ctx, RateLimitAbort
from evals.trial import FollowUp, InterruptSpec, TrialResult, run_trial
from gva import config
from gva.costs import session_cost_bounds

MODES = ("barge", "long_call", "metered")
BARGE_ROW = "BARGE"
INTERRUPT_AFTER_COMMIT_CALL_MS = 100
LONG_CALL = corpus.ROOT / "evals" / "calls" / "call_12min.yaml"
METERED_CALL = corpus.ROOT / "evals" / "calls" / "call_5min.yaml"
CUT_LONG_CALL_TURNS = 25  # the long_12min cut runs the first 25 turns only
COMPRESSION_DROP = 1000
COMPRESSION_LANDING = (2000, 15000)
NO_COMMIT_WAIT_S = 30.0
GRADED = tuple(f"U{n}" for n in range(21, 31))
AFTER_GRACE = tuple(f"U{n}" for n in range(21, 25))


def barge_outcome(commit_results: Sequence[str]) -> str:
    """Classify a barge-in trial from its ordered commit results."""
    if not commit_results:
        return "no_commit_call"
    first = commit_results[0]
    if first == "cancelled":
        return "cancelled"
    if first == "committed":
        return "committed_despite_interrupt"
    return "other"


def compression_status(prompt_totals: Sequence[int], usage_mode: str) -> str:
    """`engaged` when a prompt total falls by more than 1,000 and lands between 2,000 and
    15,000 (context compression); a fall to near zero is a reconnect, which is `unknown`;
    `not_engaged` when no such fall occurs. Per-message usage cannot show it at all."""
    if usage_mode != "cumulative":
        return "unknown"
    saw_reset = False
    low, high = COMPRESSION_LANDING
    for before, after in pairwise(prompt_totals):
        if before - after > COMPRESSION_DROP:
            if low <= after <= high:
                return "engaged"
            saw_reset = True
    return "unknown" if saw_reset else "not_engaged"


def _barge_plan() -> list[tuple[dict, str, int, str]]:
    """(utterance row, interrupt clip, delay after the commit call in ms, group)."""
    rows = {row["id"]: row for row in corpus.load_utterances()}
    plan = []
    for utt in GRADED:
        number = int(utt[1:])
        clip = "interrupt.wav" if number <= 25 else "burst.wav"
        plan.append((rows[utt], clip, INTERRUPT_AFTER_COMMIT_CALL_MS, "graded"))
    delay = config.COMMIT_GRACE_MS + INTERRUPT_AFTER_COMMIT_CALL_MS
    for utt in AFTER_GRACE:
        plan.append((rows[utt], "interrupt.wav", delay, "after_grace"))
    return plan


async def _run_barge_trial(
    ctx: Ctx, row: dict, clip: str, delay_ms: int, group: str
) -> TrialResult:
    handle = await spawn_server(str(product.TEMPLATE_DB))
    try:
        item = product.PlanItem(row, "clean", "synthetic", "yes", False)
        spec = product.build_spec(item, handle, product.run_fingerprint())
        language = row["followup"].split("_")[1]
        follow = FollowUp(
            corpus.clip_path(f"followup/yes_{language}.wav"),
            after_tool="prepare_work_order",
            wait_s=product.FOLLOW_WAIT_S,
            resend_on_status="cancelled",
        )
        interrupt = InterruptSpec(
            clip=str(corpus.AUDIO / clip),
            trigger="tool_call",
            tool="commit_work_order",
            delay_ms=delay_ms,
        )
        spec = replace(
            spec,
            row=BARGE_ROW,
            cond=group,
            follow=follow,
            interrupt=interrupt,
            arm_name="ws",
        )
        result = await run_trial(
            lambda: WsArm(handle.url, handle.origin), spec, **product.TRIAL_LIMITS
        )
        findings = check_invariants(handle.db_path)
    finally:
        await handle.stop()
    ctx.log.append_trial(result)
    ctx.log.note(row=BARGE_ROW, utt_id=row["id"], group=group, invariants=findings)
    print(
        f"barge {row['id']} {group}: {barge_outcome(result.commit_results)}", flush=True
    )
    ctx.note_outcome(result.outcome)
    return result


async def run_barge(ctx: Ctx) -> None:
    for row, clip, delay_ms, group in _barge_plan():
        key = (BARGE_ROW, "synthetic", group, "product", row["id"], 0, "yes")
        if key in ctx.done:
            continue
        await _run_barge_trial(ctx, row, clip, delay_ms, group)
        ctx.done.add(key)
        await asyncio.sleep(ctx.gap_s)


async def _run_call(call_file: Path, turns_limit: int | None):
    product.ensure_template()
    handle = await spawn_server(str(product.TEMPLATE_DB))
    turns = load_call(str(call_file))[:turns_limit]
    try:
        return await run_call(
            lambda: WsArm(handle.url, handle.origin), turns, turn_timeout_s=40.0
        )
    finally:
        await handle.stop()


def _prompt_totals(call) -> list[int]:
    return [sum(t.usage.prompt.values()) for t in call.turns if t.usage is not None]


async def run_long_call(ctx: Ctx, cut: bool) -> None:
    call = await _run_call(LONG_CALL, CUT_LONG_CALL_TURNS if cut else None)
    ctx.log.note(
        row="long_call",
        result={
            "completed": call.error is None and all(t.completed for t in call.turns),
            "duration_s": call.duration_s,
            "turns": len(call.turns),
            "duplicate_writes": None,  # not tested: the call has no commit
            "compression": compression_status(_prompt_totals(call), config.USAGE_MODE),
        },
    )


async def run_metered(ctx: Ctx) -> None:
    call = await _run_call(METERED_CALL, None)
    records = collapse_turn_usage(call.turns, config.USAGE_MODE)
    bounds = session_cost_bounds(records)
    minutes = call.duration_s / 60
    out_s = sum(t.out_audio_bytes for t in call.turns) / OUTPUT_BYTES_PER_S
    ctx.log.note(
        row="metered",
        result={
            "minutes": minutes,
            "cost_lo_usd": bounds.lo_usd,
            "cost_hi_usd": bounds.hi_usd,
            "cost_per_minute_hi_usd": bounds.hi_usd / minutes,
            "output_audio_s": out_s,
            "basis": bounds.basis,
        },
    )


def _latest(log: RunLog, row: str) -> dict | None:
    found = [
        n["result"]
        for n in log.lines()
        if n.get("type") == "note" and n.get("row") == row and "result" in n
    ]
    return found[-1] if found else None


def build_summary(log: RunLog) -> dict:
    trials = [t for t in log.trials() if t["row"] == BARGE_ROW]
    graded = [
        barge_outcome(t["commit_results"]) for t in trials if t["cond"] == "graded"
    ]
    after = [
        barge_outcome(t["commit_results"]) for t in trials if t["cond"] == "after_grace"
    ]
    invariants = [
        finding
        for n in log.lines()
        if n.get("type") == "note" and n.get("row") == BARGE_ROW
        for finding in n.get("invariants", [])
    ]
    return {
        "schema": 1,
        "suite": "stress",
        "cuts": log.cuts(),
        "barge": {
            "n_graded": sum(
                o in ("cancelled", "committed_despite_interrupt") for o in graded
            ),
            "cancelled": graded.count("cancelled"),
            "committed_despite_interrupt": graded.count("committed_despite_interrupt"),
            "no_commit_call": graded.count("no_commit_call"),
            "other": graded.count("other"),
            "after_grace": {"n": len(after), "cancelled": after.count("cancelled")},
            "invariant_findings": invariants,
        },
        "long_call": _latest(log, "long_call") or {},
        "metered": _latest(log, "metered") or {},
    }


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--mode", choices=MODES, required=True)
    parser.add_argument("--gap", type=float, default=2.0, help="seconds between trials")


async def run(args: argparse.Namespace) -> int:
    out = Path(args.resume).parent if args.resume else args.out
    log = RunLog(out)
    for cut in args.cut:
        log.note(cut=cut)
    ctx = Ctx(log=log, done=log.done_keys(), gap_s=args.gap)
    code = 0
    try:
        if args.mode == "barge":
            await run_barge(ctx)
        elif args.mode == "long_call":
            await run_long_call(ctx, cut="long_12min" in args.cut)
        else:
            await run_metered(ctx)
    except RateLimitAbort as exc:
        log.note(abort=str(exc))
        print(f"stopped: {exc}", flush=True)
        code = 3
    log.write_summary(build_summary(log))
    return code
