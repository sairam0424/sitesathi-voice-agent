"""Loading the utterance rows and audio manifest, and building trial specs from them."""

import json
from pathlib import Path
from typing import Any

import yaml

from evals.scoring import expected_from_spike
from evals.trial import FollowUp, TrialSpec

ROOT = Path(__file__).resolve().parents[1]
AUDIO = ROOT / "evals" / "audio"
UTTERANCES = ROOT / "evals" / "utterances.yaml"
CONDITIONS = ("clean", "snr15", "snr5", "snr0", "babble5")


def load_utterances() -> list[dict]:
    return yaml.safe_load(UTTERANCES.read_text(encoding="utf-8"))


def load_manifest() -> dict:
    return json.loads((AUDIO / "manifest.json").read_text(encoding="utf-8"))


def clip_bounds(relative: str) -> tuple[int, int]:
    """(speech_start_ms, speech_end_ms) of a clip under evals/audio, from the manifest."""
    entry = load_manifest()[relative]
    return entry["speech_start_ms"], entry["speech_end_ms"]


def clip_path(relative: str) -> str:
    return str(AUDIO / relative)


def utterance_spec(
    row: dict,
    cond: str,
    *,
    row_key: str,
    rep: int = 0,
    variant: str = "V1",
    fingerprint: str = "",
    snapshot: Any = None,
    arm_name: str = "adk",
    follow: FollowUp | None = None,
    set_name: str = "synthetic",
) -> TrialSpec:
    """A trial spec for one utterance row at one noise condition."""
    relative = (
        f"real/{row['id']}.wav" if set_name == "real" else f"{cond}/{row['id']}.wav"
    )
    start_ms, end_ms = clip_bounds(relative)
    return TrialSpec(
        row=row_key,
        utt_id=row["id"],
        clip=clip_path(relative),
        speech_start_ms=start_ms,
        speech_end_ms=end_ms,
        set=set_name,
        cond=cond,
        variant=variant,
        lang=row["lang"],
        rep=rep,
        expected=expected_from_spike(row),
        snapshot=snapshot,
        follow=follow,
        fingerprint=fingerprint,
        arm_name=arm_name,
    )
