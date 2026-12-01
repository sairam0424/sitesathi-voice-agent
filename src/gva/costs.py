"""Cost bounds computed from usage metadata at published list prices.

Every figure is "computed from usage_metadata at list prices, not an invoice":
the free tier produces no invoice, and the model reports tokens, not money.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from gva import config

MODALITIES = ("AUDIO", "TEXT")
_USAGE_MODES = ("per_message", "cumulative")


@dataclass(frozen=True)
class UsageRec:
    """Tokens for one turn, by modality (AUDIO and TEXT)."""

    turn: int
    prompt: Mapping[str, int]
    output: Mapping[str, int]


@dataclass(frozen=True)
class CostBounds:
    lo_usd: float
    hi_usd: float
    basis: str


def _per_token(kind: str, modality: str) -> float:
    return config.PRICES_USD_PER_M[f"{modality.lower()}_{kind}"] / 1_000_000


def _filled(tokens: Mapping[str, int]) -> dict[str, float]:
    unknown = set(tokens) - set(MODALITIES)
    if unknown:
        raise ValueError(f"unknown modality keys: {sorted(unknown)}")
    return {m: float(tokens.get(m, 0)) for m in MODALITIES}


def cost_usd(prompt: Mapping[str, int], output: Mapping[str, int]) -> float:
    """Price one set of prompt (input) and output tokens."""
    p, o = _filled(prompt), _filled(output)
    return sum(
        p[m] * _per_token("in", m) + o[m] * _per_token("out", m) for m in MODALITIES
    )


def _add(a: Mapping[str, float], b: Mapping[str, float]) -> dict[str, float]:
    return {m: a[m] + b[m] for m in MODALITIES}


def _scaled_to_cap(context: Mapping[str, float], cap: int) -> dict[str, float]:
    total = sum(context.values())
    if total <= cap or total == 0:
        return dict(context)
    factor = cap / total
    return {m: context[m] * factor for m in MODALITIES}


def session_cost_bounds(
    log: list[UsageRec],
    window_cap: int = config.COMPRESSION_TRIGGER,
    usage_mode: str | None = None,
) -> CostBounds:
    """Low and high cost bounds for a session.

    Low: price each turn's new prompt tokens once, plus its output.
    High: every turn re-bills the whole accumulated context (all earlier prompt
    and output tokens plus this turn's new prompt tokens) at input rates, capped
    at `window_cap` tokens, because context-window compression bounds what is
    carried forward.

    In "per_message" mode a record's prompt tokens are that turn's new tokens; in
    "cumulative" mode they are the whole context so far and the new tokens are the
    increase over the previous turn (never below zero: compression can shrink it).
    """
    mode = usage_mode or config.USAGE_MODE
    if mode not in _USAGE_MODES:
        raise ValueError(f"usage_mode must be one of {_USAGE_MODES}")

    zero = {m: 0.0 for m in MODALITIES}
    previous_prompt = dict(zero)
    new_so_far = dict(zero)
    outputs_so_far = dict(zero)
    lo = hi = 0.0

    for rec in log:
        prompt, output = _filled(rec.prompt), _filled(rec.output)
        if mode == "per_message":
            new = prompt
        else:
            new = {m: max(0.0, prompt[m] - previous_prompt[m]) for m in MODALITIES}
            previous_prompt = prompt
        lo += cost_usd(new, output)

        new_so_far = _add(new_so_far, new)
        context = _scaled_to_cap(_add(new_so_far, outputs_so_far), window_cap)
        hi += cost_usd(context, output)
        outputs_so_far = _add(outputs_so_far, output)

    basis = (
        "computed from usage_metadata at list prices as of "
        f"{config.PRICES_AS_OF}, not an invoice"
    )
    return CostBounds(lo_usd=lo, hi_usd=hi, basis=basis)


def _modality_key(modality: object) -> str:
    name = getattr(modality, "name", None) or str(modality)
    return "AUDIO" if name.upper().endswith("AUDIO") else "TEXT"


def usage_to_rec(usage_metadata: object, turn: int) -> UsageRec:
    """Turn an ADK or genai usage object into a UsageRec.

    Missing detail lists count as empty. Every modality other than AUDIO (TEXT,
    IMAGE, VIDEO, DOCUMENT, unspecified) is folded into TEXT, and thinking
    tokens are added to the text output.
    """
    prompt = {m: 0 for m in MODALITIES}
    output = {m: 0 for m in MODALITIES}

    for detail in getattr(usage_metadata, "prompt_tokens_details", None) or []:
        prompt[_modality_key(detail.modality)] += detail.token_count or 0
    for detail in getattr(usage_metadata, "candidates_tokens_details", None) or []:
        output[_modality_key(detail.modality)] += detail.token_count or 0

    thoughts = getattr(usage_metadata, "thoughts_token_count", None)
    if thoughts:
        output["TEXT"] += thoughts

    return UsageRec(turn=turn, prompt=prompt, output=output)
