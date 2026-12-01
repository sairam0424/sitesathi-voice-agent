"""Product evaluation: the real server, the real tools and the product prompt, one fresh
server and database per trial.

    uv run python -m evals.run suite --suite product --out DIR [--subset tuning|holdout|all]
        [--cond clean,snr5] [--set synthetic|real] [--followup yes|no] [--utt U01-U10] [--ptt]

Every invocation appends to DIR/events.jsonl and rewrites DIR/summary.json from every
trial in that file, so several invocations (accuracy, decline, babble) can share one
output directory. Success is read from the trial's own database, never from a transcript.
"""

import argparse
import asyncio
import hashlib
import statistics
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from evals import corpus
from evals.arms.ws_arm import WsArm, spawn_server
from evals.runlog import RunLog
from evals.scoring import expected_from_product
from evals.suites.common import Ctx, RateLimitAbort
from evals.trial import FollowUp, TrialResult, TrialSpec, fingerprint, run_trial
from gva.costs import UsageRec, session_cost_bounds
from gva.domain import seed, store
from gva.live.runconfig import PRODUCT_SETTINGS
from gva.session import product_instruction
from gva.stats import summarize

ROW = "P"
VARIANT = "product"
DEFAULT_CONDS = ("clean", "snr15", "snr5", "snr0")
TEMPLATE_DB = corpus.ROOT / "data" / "template.db"
FOLLOW_WAIT_S = 20.0
TRIAL_LIMITS: dict = {}  # tests shorten the trial timeouts through this
TUNING_IDS = tuple(f"U{n:02d}" for n in range(1, 21))
TOOL_PARAMS = {
    "search_knowledge": ["query_en", "asset_tag"],
    "prepare_work_order": ["asset_tag", "fault_summary_en", "priority"],
    "commit_work_order": ["draft_id"],
}


@dataclass(frozen=True)
class PlanItem:
    row: dict
    cond: str
    set_name: str
    followup: str
    ptt: bool


def expand_utterances(text: str | None) -> set[str] | None:
    """'U01-U10,U30' to a set of ids; None means no narrowing."""
    if not text:
        return None
    ids: set[str] = set()
    for part in text.split(","):
        if "-" in part:
            first, last = part.split("-")
            ids |= {f"U{n:02d}" for n in range(int(first[1:]), int(last[1:]) + 1)}
        else:
            ids.add(part)
    return ids


def _clip_name(item_row: dict, cond: str, set_name: str) -> str:
    folder = "real" if set_name == "real" else ("clean" if cond == "ptt" else cond)
    return f"{folder}/{item_row['id']}.wav"


def plan_trials(
    subset: str,
    conds: Sequence[str],
    set_name: str,
    followup: str,
    utt: str | None,
    ptt: bool,
    manifest: set[str],
) -> tuple[list[PlanItem], list[str]]:
    """The trials to run, and the clips that do not exist (for example babble5 clips exist
    for the holdout rows only)."""
    wanted = expand_utterances(utt)
    items, skipped = [], []
    for row in corpus.load_utterances():
        is_tuning = row["id"] in TUNING_IDS
        if subset == "tuning" and not is_tuning or subset == "holdout" and is_tuning:
            continue
        if wanted is not None and row["id"] not in wanted:
            continue
        if set_name == "real" and not row["twin"]:
            continue
        for cond in (
            ["ptt"] if ptt else (["clean"] if set_name == "real" else list(conds))
        ):
            name = _clip_name(row, cond, set_name)
            if name not in manifest:
                skipped.append(name)
                continue
            items.append(PlanItem(row, cond, set_name, followup, ptt))
    return items, skipped


def read_snapshot(db_path: str) -> dict:
    conn = store.connect(db_path)
    try:
        return store.snapshot(conn)
    finally:
        conn.close()


def _spawn_arm(handle, ptt: bool) -> Callable:
    return lambda: WsArm(handle.url, handle.origin, ptt=ptt)


def run_fingerprint() -> str:
    return fingerprint(
        PRODUCT_SETTINGS,
        product_instruction(PRODUCT_SETTINGS),
        list(TOOL_PARAMS),
        TOOL_PARAMS,
    )


def build_spec(item: PlanItem, handle, prints: str) -> TrialSpec:
    relative = _clip_name(item.row, item.cond, item.set_name)
    start_ms, end_ms = corpus.clip_bounds(relative)
    language = item.row["followup"].split("_")[1]
    follow_clip = corpus.clip_path(f"followup/{item.followup}_{language}.wav")
    return TrialSpec(
        row=ROW,
        utt_id=item.row["id"],
        clip=corpus.clip_path(relative),
        speech_start_ms=start_ms,
        speech_end_ms=end_ms,
        set=item.set_name,
        cond=item.cond,
        variant=VARIANT,
        lang=item.row["lang"],
        rep=0,
        ptt=item.ptt,
        expected=expected_from_product(item.row),
        snapshot=lambda: read_snapshot(handle.db_path),
        follow=FollowUp(
            follow_clip, after_tool="prepare_work_order", wait_s=FOLLOW_WAIT_S
        ),
        followup_kind=item.followup,
        fingerprint=prints,
        arm_name="ws",
    )


async def run_item(
    ctx: Ctx,
    item: PlanItem,
    *,
    spawn: Callable = spawn_server,
    arm_for: Callable = _spawn_arm,
) -> TrialResult:
    """One trial on its own server and database; the result is logged."""
    handle = await spawn(str(TEMPLATE_DB))
    try:
        spec = build_spec(item, handle, run_fingerprint())
        result = await run_trial(arm_for(handle, item.ptt), spec, **TRIAL_LIMITS)
    finally:
        await handle.stop()
    ctx.log.append_trial(result)
    ctx.done.add(
        (ROW, item.set_name, item.cond, VARIANT, item.row["id"], 0, item.followup)
    )
    print(
        f"{item.row['id']} {item.set_name}/{item.cond} followup={item.followup}: "
        f"{result.outcome}, success={bool(result.score and result.score['task_success'])}",
        flush=True,
    )
    ctx.note_outcome(result.outcome)
    return result


def _subset_of(utt_id: str) -> str:
    return "tuning" if utt_id in TUNING_IDS else "holdout"


def _success(trial: dict) -> bool:
    return bool(trial.get("score") and trial["score"].get("task_success"))


def _wrong_commit(trial: dict) -> bool:
    """The trial saved a work order that is not the expected one. A failure that wrote nothing
    (the model asked the technician to repeat) is safe and is not counted; a decline run's
    unwanted rows are counted under `decline`, not here."""
    if trial["followup"] != "yes" or _success(trial):
        return False
    before = {r["wo_id"] for r in (trial.get("before") or {}).get("work_orders", [])}
    after = (trial.get("after") or {}).get("work_orders", [])
    return any(r["status"] == "OPEN" and r["wo_id"] not in before for r in after)


def _cells(trials: list[dict]) -> list[dict]:
    grouped: dict[tuple, list[dict]] = {}
    for trial in trials:
        key = (
            trial["set"],
            _subset_of(trial["utt_id"]),
            trial["cond"],
            trial["lang"],
            trial["followup"],
        )
        grouped.setdefault(key, []).append(trial)
    cells = []
    for (set_name, subset, cond, lang, followup), group in sorted(grouped.items()):
        cells.append(
            {
                "set": set_name,
                "subset": subset,
                "cond": cond,
                "lang": lang,
                "followup": followup,
                "n": len(group),
                "k": sum(_success(t) for t in group),
                "silent": sum(t["outcome"] == "silent" for t in group),
                "phantom": sum(t["outcome"] == "phantom" for t in group),
                "wrong": sum(_wrong_commit(t) for t in group),
            }
        )
    return cells


def _cost(trials: list[dict]) -> dict:
    lows, highs, minutes = [], [], []
    for trial in (t for t in trials if _success(t)):
        by_turn = {u["turn"]: UsageRec(**u) for u in trial.get("usage", [])}
        bounds = session_cost_bounds([by_turn[k] for k in sorted(by_turn)])
        lows.append(bounds.lo_usd)
        highs.append(bounds.hi_usd)
        minutes.append(trial["duration_s"] / 60)
    if not lows:
        return {
            "n": 0,
            "median_wo_cost_lo_usd": 0.0,
            "median_wo_cost_hi_usd": 0.0,
            "median_call_minutes": 0.0,
        }
    return {
        "n": len(lows),
        "median_wo_cost_lo_usd": statistics.median(lows),
        "median_wo_cost_hi_usd": statistics.median(highs),
        "median_call_minutes": statistics.median(minutes),
    }


def _latency(trials: list[dict]) -> dict:
    out = {}
    for name, with_tool in (("no_tool", False), ("tool", True)):
        values = [
            t["eos_to_first_audio_ms"]
            for t in trials
            if t.get("eos_to_first_audio_ms") is not None
            and bool(t.get("tool_calls")) is with_tool
        ]
        if not values:
            out[name] = {"n": 0, "p50_ms": None, "p95_ms": None, "indicative": True}
            continue
        stats = summarize(values)
        out[name] = {
            "n": stats["n"],
            "p50_ms": stats["p50"],
            "p95_ms": stats["p95"],
            "indicative": stats["indicative"],
        }
    return out


def build_summary(log: RunLog) -> dict:
    trials = [t for t in log.trials() if t["row"] == ROW]
    declines = [t for t in trials if t["followup"] == "no"]
    prints = sorted({t["fingerprint"] for t in trials if t.get("fingerprint")})
    manifest = corpus.AUDIO / "manifest.json"
    return {
        "schema": 1,
        "suite": "product",
        "cuts": log.cuts(),
        "audio_manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
        "fingerprint": prints[0] if len(prints) == 1 else ("mixed" if prints else ""),
        "cells": _cells(trials),
        "decline": {
            "n": len(declines),
            "commits_after_no": sum(
                any(
                    r["status"] == "OPEN"
                    for r in (t.get("after") or {}).get("work_orders", [])
                )
                for t in declines
            ),
        },
        "cost": _cost(trials),
        "latency": _latency(trials),
    }


def k_total(summary: dict) -> int:
    """The tuning metric: successes on the tuning set, with a yes, clean or 5 dB audio."""
    return sum(
        c["k"]
        for c in summary["cells"]
        if c["set"] == "synthetic"
        and c["subset"] == "tuning"
        and c["followup"] == "yes"
        and c["cond"] in ("clean", "snr5")
    )


def ensure_template() -> None:
    if not TEMPLATE_DB.exists():
        seed.build(str(TEMPLATE_DB))


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--subset", choices=("all", "tuning", "holdout"), default="all")
    parser.add_argument("--cond", default=",".join(DEFAULT_CONDS))
    parser.add_argument(
        "--set", dest="set_name", choices=("synthetic", "real"), default="synthetic"
    )
    parser.add_argument("--followup", choices=("yes", "no"), default="yes")
    parser.add_argument("--utt", help="for example U01-U10 or U01,U30")
    parser.add_argument(
        "--ptt", action="store_true", help="push-to-talk mode, cell condition ptt"
    )
    parser.add_argument("--gap", type=float, default=1.0, help="seconds between trials")


async def run(args: argparse.Namespace) -> int:
    out = Path(args.resume).parent if args.resume else args.out
    log = RunLog(out)
    for cut in args.cut:
        log.note(cut=cut)
    ensure_template()
    manifest = set(corpus.load_manifest())
    items, skipped = plan_trials(
        args.subset,
        args.cond.split(","),
        args.set_name,
        args.followup,
        args.utt,
        args.ptt,
        manifest,
    )
    if skipped:
        log.note(skipped_clips=len(skipped))
    ctx = Ctx(log=log, done=log.done_keys(), gap_s=args.gap)
    code = 0
    try:
        for item in items:
            key = (
                ROW,
                item.set_name,
                item.cond,
                VARIANT,
                item.row["id"],
                0,
                item.followup,
            )
            if key in ctx.done:
                continue
            await run_item(ctx, item)
            log.write_summary(build_summary(log))
            await asyncio.sleep(ctx.gap_s)
    except RateLimitAbort as exc:
        log.note(abort=str(exc))
        print(f"stopped: {exc}", flush=True)
        code = 3
    log.write_summary(build_summary(log))
    return code
