"""Pieces shared by the evaluation suites: the run context and the rate-limit abort."""

import asyncio
import inspect
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from evals import corpus
from evals.runlog import RunLog
from evals.stub_tools import StubBackend
from evals.trial import TrialResult, TrialSpec, fingerprint, run_trial
from gva.agent import build_voice_agent, wrap_tools
from gva.live.bridge import AdkArm
from gva.live.runconfig import LiveSettings
from gva.stats import summarize

RATE_LIMIT_STREAK = 3


class RateLimitAbort(RuntimeError):
    """Three trials in a row were rate limited; the suite stops."""


@dataclass
class Ctx:
    """The log being appended to, the keys already in it, and the rate-limit streak."""

    log: RunLog
    done: set
    gap_s: float = 2.0
    streak: int = 0

    def note_outcome(self, outcome: str) -> None:
        self.streak = self.streak + 1 if outcome == "rate_limited" else 0
        if self.streak >= RATE_LIMIT_STREAK:
            raise RateLimitAbort(f"{self.streak} rate-limited trials in a row")


# --- helpers shared by the spike suites ---------------------------------------------

@dataclass(frozen=True)
class Setup:
    """What one trial runs against: live settings, the instruction, the stub tools the
    model gets (by name) and any explicit tool behaviours."""

    settings: LiveSettings
    instruction: str
    tools: tuple[str, ...] = ()
    behaviors: Mapping[str, str] = field(default_factory=dict)


def build_trial_parts(setup: Setup) -> tuple[Callable[[], AdkArm], StubBackend, str]:
    """A fresh backend, the arm factory over its agent, and the run fingerprint."""
    backend = StubBackend()
    available = backend.all_tools()
    funcs = {name: available[name] for name in setup.tools}
    agent = build_voice_agent(
        wrap_tools(funcs, setup.settings.search_behavior, dict(setup.behaviors)),
        setup.instruction,
    )
    params = {name: list(inspect.signature(fn).parameters) for name, fn in funcs.items()}
    prints = fingerprint(setup.settings, setup.instruction, list(funcs), params)
    return (lambda: AdkArm(agent, setup.settings)), backend, prints


def clip_spec(row: str, relative: str, utt_id: str, rep: int, prints: str, **extra: Any) -> TrialSpec:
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


async def run_logged(ctx: Ctx, setup: Setup, make_spec: Callable, **limits: Any) -> TrialResult | None:
    """Run one trial unless the log already holds it, then log it."""
    arm_factory, backend, prints = build_trial_parts(setup)
    spec = make_spec(prints, backend)
    key = (spec.row, spec.set, spec.cond, spec.variant, spec.utt_id, spec.rep, spec.followup_kind)
    if key in ctx.done:
        return None
    result = await run_trial(arm_factory, spec, **limits)
    ctx.log.append_trial(result)
    ctx.done.add(key)
    eos = result.eos_to_first_audio_ms
    shown = f"{eos:.0f} ms" if eos is not None else "no audio"
    print(f"{spec.row} {spec.utt_id} rep{spec.rep}: {result.outcome}, {shown}", flush=True)
    ctx.note_outcome(result.outcome)
    await asyncio.sleep(ctx.gap_s)
    return result


def pending_row() -> dict:
    return {"status": "pending", "n": 0, "success": 0, "metrics": {}, "fingerprints": []}


def task_success(trial: Mapping) -> bool:
    return bool(trial.get("score") and trial["score"].get("task_success"))


def add_stats(row: dict, trials: Sequence[Mapping], field_name: str, prefix: str) -> None:
    """Add p50, p95, min, max and n of `field_name` to the row's metrics under `prefix`."""
    values = [t[field_name] for t in trials if t.get(field_name) is not None]
    if not values:
        return
    stats = summarize(values)
    row["metrics"].update({f"{prefix}_{k}": stats[k] for k in ("p50", "p95", "min", "max")})
    row["metrics"][f"{prefix}_n"] = stats["n"]
