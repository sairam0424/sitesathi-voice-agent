"""Spike A: latency and basic behaviour. Rows S1, S2, S3, S6 (with S6b), S7, S8, S11.

    uv run python -m evals.run suite --suite spike_a --out evals/results/spikeA [--rows S1,S2]

Every trial is appended to events.jsonl as it finishes, and summary.json is rebuilt
from that log after each row, so a stopped run resumes where it left off.
"""

import argparse
import asyncio
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from evals import corpus
from evals.call_runner import (
    OUTPUT_BYTES_PER_S,
    CallResult,
    collapse_turn_usage,
    load_call,
    run_call,
)
from evals.profiles import VARIANTS
from evals.report import summarize_trials
from evals.runlog import RunLog
from evals.stub_tools import StubBackend
from evals.trial import (
    InterruptSpec,
    TrialSpec,
    fingerprint,
    run_trial,
)
from evals.usage_mode import decide_usage_mode
from gva.agent import build_voice_agent, wrap_tools
from gva.costs import session_cost_bounds
from gva.live.bridge import AdkArm
from gva.live.runconfig import LiveSettings
from gva.stats import summarize

ROWS = ("S1", "S2", "S3", "S6", "S7", "S7c", "S8", "S11")
CONNECT_LIMIT_MS = 15_000
RESPOND_LIMIT_MS = 8_000
HAAN_TUNE_BELOW = 9
RATE_LIMIT_STREAK = 3
CALL_FILE = corpus.ROOT / "evals" / "calls" / "call_5min.yaml"
LOG_FAULT_PARAMS = {"log_fault": ["asset_tag", "fault_summary_en", "priority"]}
FIRST_TEN = tuple(f"U{i:02d}" for i in range(1, 11))
FIRST_TWENTY = tuple(f"U{i:02d}" for i in range(1, 21))
GENERAL_NO_INTERRUPT = tuple(f"G{i:02d}" for i in range(1, 10))


class RateLimitAbort(RuntimeError):
    """Three trials in a row were rate limited; the suite stops."""


class GateFailed(RuntimeError):
    """S1 connected fewer than 10 of 10 times; everything else waits for a diagnosis."""


@dataclass(frozen=True)
class Setup:
    settings: LiveSettings
    instruction: str
    with_tools: bool


@dataclass
class Ctx:
    log: RunLog
    done: set
    gap_s: float = 2.0
    streak: int = 0

    def note_outcome(self, outcome: str) -> None:
        self.streak = self.streak + 1 if outcome == "rate_limited" else 0
        if self.streak >= RATE_LIMIT_STREAK:
            raise RateLimitAbort(f"{self.streak} rate-limited trials in a row")


def _build(setup: Setup) -> tuple[Callable[[], AdkArm], StubBackend, str]:
    backend = StubBackend()
    funcs = backend.tools() if setup.with_tools else {}
    agent = build_voice_agent(
        wrap_tools(funcs, setup.settings.search_behavior), setup.instruction
    )
    params = {name: LOG_FAULT_PARAMS[name] for name in funcs}
    prints = fingerprint(setup.settings, setup.instruction, list(funcs), params)
    return (lambda: AdkArm(agent, setup.settings)), backend, prints


def _clip_spec(row: str, relative: str, utt_id: str, rep: int, prints: str, **extra):
    start_ms, end_ms = corpus.clip_bounds(relative)
    return TrialSpec(
        row=row,
        utt_id=utt_id,
        clip=corpus.clip_path(relative),
        speech_start_ms=start_ms,
        speech_end_ms=end_ms,
        rep=rep,
        fingerprint=prints,
        **extra,
    )


async def _run(ctx: Ctx, setup: Setup, make_spec: Callable, **limits) -> None:
    """Run one trial unless the log already holds it, then log it."""
    arm_factory, backend, prints = _build(setup)
    spec = make_spec(prints, backend)
    key = (spec.row, spec.set, spec.cond, spec.variant, spec.utt_id, spec.rep, None)
    if key in ctx.done:
        return
    result = await run_trial(arm_factory, spec, **limits)
    ctx.log.append_trial(result)
    ctx.done.add(key)
    eos = result.eos_to_first_audio_ms
    shown = f"{eos:.0f} ms" if eos is not None else "no audio"
    print(
        f"{spec.row} {spec.utt_id} rep{spec.rep}: {result.outcome}, {shown}", flush=True
    )
    ctx.note_outcome(result.outcome)
    await asyncio.sleep(ctx.gap_s)


def _v1(with_tools: bool) -> Setup:
    settings, instruction = VARIANTS["V1"]
    return Setup(settings, instruction, with_tools)


async def run_s1(ctx: Ctx) -> None:
    for rep in range(10):
        await _run(
            ctx,
            _v1(False),
            lambda p, b, rep=rep: _clip_spec("S1", "general/G01.wav", "G01", rep, p),
            silent_s=15.0,
            hard_cap_s=45.0,
        )
    trials = [t for t in ctx.log.trials() if t["row"] == "S1"]
    connected = sum(_connected(t) for t in trials)
    if len(trials) >= 10 and connected < 10:
        raise GateFailed(f"S1 connected {connected} of {len(trials)} times")


async def run_s2(ctx: Ctx) -> None:
    for rep in range(3):
        for clip_id in GENERAL_NO_INTERRUPT:
            await _run(
                ctx,
                _v1(False),
                lambda p, b, c=clip_id, r=rep: _clip_spec(
                    "S2", f"general/{c}.wav", c, r, p
                ),
            )


def _utterances(ids: Sequence[str]) -> list[dict]:
    return [row for row in corpus.load_utterances() if row["id"] in ids]


async def run_s3(ctx: Ctx) -> None:
    for rep in range(2):
        for row in _utterances(FIRST_TEN):
            await _run(
                ctx,
                _v1(True),
                lambda p, b, row=row, r=rep: corpus.utterance_spec(
                    row,
                    "clean",
                    row_key="S3",
                    rep=r,
                    fingerprint=p,
                    snapshot=b.snapshot,
                ),
            )


async def run_s6(ctx: Ctx) -> None:
    interrupt = InterruptSpec(
        clip=str(corpus.AUDIO / "interrupt.wav"),
        trigger="first_audio",
        tool=None,
        delay_ms=1000,
    )
    for rep in range(10):
        await _run(
            ctx,
            _v1(False),
            lambda p, b, r=rep: _clip_spec(
                "S6", "general/G10.wav", "G10", r, p, interrupt=interrupt
            ),
        )


def _responds(trial: dict) -> bool:
    ms = trial.get("eos_to_first_audio_ms")
    return ms is not None and ms <= RESPOND_LIMIT_MS


async def run_s7(ctx: Ctx) -> None:
    for name in ("hello", "haan", "nahi"):
        for rep in range(10):
            await _run(
                ctx,
                _v1(False),
                lambda p, b, n=name, r=rep: _clip_spec(
                    f"S7.{n}", f"short_clips/{n}.wav", n, r, p
                ),
            )
    haan = [t for t in ctx.log.trials() if t["row"] == "S7.haan"]
    if len(haan) >= 10 and sum(_responds(t) for t in haan) < HAAN_TUNE_BELOW:
        settings, instruction = VARIANTS["V1"]
        tuned = Setup(replace(settings, vad_tuned=True), instruction, False)
        for rep in range(10):
            await _run(
                ctx,
                tuned,
                lambda p, b, r=rep: _clip_spec(
                    "S7.haan.tuned", "short_clips/haan.wav", "haan", r, p
                ),
            )



CONTROL_CLIPS = ("yes_en", "yes_hi", "no_hi")  # 1.2 to 1.5 s: the same test on longer clips


async def run_s7c(ctx: Ctx) -> None:
    """Control for S7: do clips of a normal "yes" or "no" length get an answer?"""
    for name in CONTROL_CLIPS:
        for rep in range(5):
            await _run(
                ctx,
                _v1(False),
                lambda p, b, n=name, r=rep: _clip_spec(
                    f"S7c.{n}", f"followup/{n}.wav", n, r, p
                ),
            )


async def run_s8(ctx: Ctx) -> None:
    for row in _utterances(FIRST_TWENTY):
        for variant in ("V1", "V2"):
            settings, instruction = VARIANTS[variant]
            await _run(
                ctx,
                Setup(settings, instruction, True),
                lambda p, b, row=row, v=variant: corpus.utterance_spec(
                    row,
                    "clean",
                    row_key=f"S8.{v}",
                    variant=v,
                    fingerprint=p,
                    snapshot=b.snapshot,
                ),
            )


def _s11_result(call: CallResult, prints: str) -> dict:
    turn_rows, previous_out_s = [], 0.0
    for turn in call.turns:
        prompt = turn.usage.prompt if turn.usage else None
        turn_rows.append(
            {
                "prompt_total": sum(prompt.values()) if prompt is not None else None,
                "sent_s": turn.sent_s,
                "prev_out_s": previous_out_s,
            }
        )
        previous_out_s = turn.out_audio_bytes / OUTPUT_BYTES_PER_S
    mode, detail = decide_usage_mode(turn_rows)
    minutes = call.duration_s / 60
    bounds = {
        m: session_cost_bounds(collapse_turn_usage(call.turns, m), usage_mode=m)
        for m in ("per_message", "cumulative")
    }
    chosen = bounds[mode]
    return {
        "fingerprint": prints,
        "usage_mode": mode,
        "usage_mode_detail": detail,
        "minutes": minutes,
        "cost_lo_usd": chosen.lo_usd,
        "cost_hi_usd": chosen.hi_usd,
        "cost_per_min_lo_usd": chosen.lo_usd / minutes,
        "cost_per_min_hi_usd": chosen.hi_usd / minutes,
        "cost_under_both_modes_usd": {
            m: [b.lo_usd, b.hi_usd] for m, b in bounds.items()
        },
        "basis": chosen.basis,
        "turns": [
            {
                **row,
                "index": t.index,
                "clip": t.clip,
                "completed": t.completed,
                "tool_calls": t.tool_calls,
                "usage_events": t.usage_events,
                "out_audio_s": t.out_audio_bytes / OUTPUT_BYTES_PER_S,
                "output_tokens": sum(t.usage.output.values()) if t.usage else None,
            }
            for t, row in zip(call.turns, turn_rows, strict=True)
        ],
    }


async def run_s11(ctx: Ctx) -> None:
    if any(n.get("type") == "note" and "s11" in n for n in ctx.log.lines()):
        return
    arm_factory, _backend, prints = _build(_v1(True))
    call = await run_call(arm_factory, load_call(str(CALL_FILE)))
    if call.error:
        ctx.log.note(row="S11", error=call.error)
        print(f"S11: call ended with an error: {call.error}", flush=True)
        return
    result = _s11_result(call, prints)
    ctx.log.note(row="S11", s11=result)
    print(f"S11: usage_mode={result['usage_mode']}", flush=True)


RUNNERS = {
    "S1": run_s1,
    "S2": run_s2,
    "S3": run_s3,
    "S6": run_s6,
    "S7": run_s7,
    "S8": run_s8,
    "S11": run_s11,
    "S7c": run_s7c,
}


def _connected(trial: dict) -> bool:
    ms = trial.get("setup_ms")
    return ms is not None and ms <= CONNECT_LIMIT_MS and not trial.get("setup_failed")


def _task_success(trial: dict) -> bool:
    return bool(trial.get("score") and trial["score"].get("task_success"))


def _ms_between(
    trial: dict, later: str, earlier: str = "interrupt_onset_t"
) -> float | None:
    metrics = trial.get("metrics") or {}
    a, b = metrics.get(later), metrics.get(earlier)
    return None if a is None or b is None else (a - b) * 1000


def _add_stats(row: dict, trials: Sequence[dict], field: str, prefix: str) -> None:
    values = [t[field] for t in trials if t.get(field) is not None]
    if not values:
        return
    stats = summarize(values)
    row["metrics"].update(
        {f"{prefix}_{k}": stats[k] for k in ("p50", "p95", "min", "max")}
    )
    row["metrics"][f"{prefix}_n"] = stats["n"]


def _pending() -> dict:
    return {
        "status": "pending",
        "n": 0,
        "success": 0,
        "metrics": {},
        "fingerprints": [],
    }


def _s6_rows(trials: list[dict]) -> dict:
    if not trials:
        return {"S6": _pending(), "S6b": _pending()}
    derived = [
        {
            **t,
            "cutoff_ms": _ms_between(t, "last_audio_before_interrupted_t"),
            "to_last_audio_ms": _ms_between(t, "last_audio_t"),
        }
        for t in trials
    ]
    s6 = summarize_trials(
        derived, value="cutoff_ms", is_success=lambda t: bool(t["interrupted"])
    )
    s6["metrics"]["interrupted_seen"] = s6["success"]
    _add_stats(s6, derived, "to_last_audio_ms", "to_last_audio")
    s6b = summarize_trials(
        derived,
        value="onset_to_interrupted_ms",
        is_success=lambda t: t["onset_to_interrupted_ms"] is not None,
    )
    if s6b["success"] == 0:
        s6b["status"] = "SKIPPED: no interrupted events"
    return {"S6": s6, "S6b": s6b}


def _s7_rows(by_row: dict[str, list[dict]]) -> dict:
    rows = {}
    for key in ("S7.hello", "S7.haan", "S7.nahi"):
        trials = by_row.get(key, [])
        rows[key] = (
            summarize_trials(trials, is_success=_responds) if trials else _pending()
        )
        rows[key]["metrics"]["responds"] = rows[key]["success"]
    haan = rows["S7.haan"]
    if "S7.haan.tuned" in by_row:
        tuned = summarize_trials(by_row["S7.haan.tuned"], is_success=_responds)
        tuned["metrics"]["responds"] = tuned["success"]
        rows["S7.haan.tuned"] = tuned
    elif haan["n"] >= 10 and haan["success"] >= HAAN_TUNE_BELOW:
        rows["S7.haan.tuned"] = {
            **_pending(),
            "status": f"SKIPPED: haan responded {haan['success']} of 10 under default VAD",
        }
    else:
        rows["S7.haan.tuned"] = _pending()
    return rows



def _s7c_rows(by_row: dict[str, list[dict]]) -> dict:
    rows = {}
    for name in CONTROL_CLIPS:
        trials = by_row.get(f"S7c.{name}", [])
        row = summarize_trials(trials, is_success=_responds) if trials else _pending()
        row["metrics"]["responds"] = row["success"]
        rows[f"S7c.{name}"] = row
    return rows


def _s11_row(notes: list[dict]) -> dict:
    found = [n["s11"] for n in notes if n.get("type") == "note" and "s11" in n]
    if not found:
        return _pending()
    result = found[-1]
    completed = sum(t["completed"] for t in result["turns"])
    metrics = {
        "minutes": result["minutes"],
        "cost_lo_usd": result["cost_lo_usd"],
        "cost_hi_usd": result["cost_hi_usd"],
        "cost_per_min_lo_usd": result["cost_per_min_lo_usd"],
        "cost_per_min_hi_usd": result["cost_per_min_hi_usd"],
        "turns_completed": completed,
    }
    return {
        "status": "ok",
        "n": len(result["turns"]),
        "success": completed,
        "metrics": metrics,
        "fingerprints": [result["fingerprint"]],
        "result": result,
    }


def build_summary(log: RunLog) -> dict:
    trials = log.trials()
    by_row: dict[str, list[dict]] = {}
    for trial in trials:
        by_row.setdefault(trial["row"], []).append(trial)

    def block(key: str, **kwargs) -> dict:
        found = by_row.get(key)
        return summarize_trials(found, **kwargs) if found else _pending()

    s1 = block("S1", value="setup_ms", is_success=_connected)
    s3 = block("S3", is_success=_task_success)
    if by_row.get("S3"):
        _add_stats(s3, by_row["S3"], "answer_after_tool_ms", "answer_after_tool")
    rows = {"S1": s1, "S2": block("S2"), "S3": s3}
    rows.update(_s6_rows(by_row.get("S6", [])))
    rows.update(_s7_rows(by_row))
    rows.update(_s7c_rows(by_row))
    rows["S8.V1"] = block("S8.V1", is_success=_task_success)
    rows["S8.V2"] = block("S8.V2", is_success=_task_success)
    rows["S11"] = _s11_row(log.lines())
    return {"schema": 1, "suite": "spike_a", "rows": rows, "cuts": log.cuts()}


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--rows", help="comma-separated row ids, default all")
    parser.add_argument(
        "--gap", type=float, default=2.0, help="seconds between sessions"
    )


async def run(args: argparse.Namespace) -> int:
    out = Path(args.resume).parent if args.resume else args.out
    log = RunLog(out)
    selected = [r for r in (args.rows or "").split(",") if r] or list(ROWS)
    unknown = [r for r in selected if r not in RUNNERS]
    if unknown:
        print(f"unknown rows: {unknown}; choose from {list(ROWS)}")
        return 2
    for cut in args.cut:
        log.note(cut=cut)
    ctx = Ctx(log=log, done=log.done_keys(), gap_s=args.gap)
    code = 0
    try:
        for row_id in selected:
            await RUNNERS[row_id](ctx)
            log.write_summary(build_summary(log))
    except RateLimitAbort as exc:
        log.note(abort=str(exc))
        print(f"stopped: {exc}", flush=True)
        code = 3
    except GateFailed as exc:
        log.note(abort=str(exc))
        print(f"stopped at the S1 gate: {exc}", flush=True)
        code = 4
    log.write_summary(build_summary(log))
    return code
