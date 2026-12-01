"""Constants and environment loading shared by the whole project."""

import os
from pathlib import Path

from dotenv import load_dotenv

from gva.pricedate import PRICES_AS_OF

__all__ = [
    "COMMIT_GRACE_MS",
    "COMPRESSION_TARGET",
    "COMPRESSION_TRIGGER",
    "FRAME_SAMPLES",
    "IN_RATE",
    "LIVE_MODEL",
    "OUT_RATE",
    "PRICES_AS_OF",
    "PRICES_USD_PER_M",
    "READBACK_TTL_S",
    "SEARCH_TOOL_BEHAVIOR",
    "USAGE_MODE",
    "load_env",
]

LIVE_MODEL = "gemini-3.8-live"
IN_RATE = 16000
OUT_RATE = 24000
FRAME_SAMPLES = 640  # 40 ms at 16 kHz

COMPRESSION_TRIGGER = 25000
COMPRESSION_TARGET = 8000

SEARCH_TOOL_BEHAVIOR = "BLOCKING"
# min(800, max(250, ceil(S6b p95) + 50)) with the S6b p95 of 243.7 ms over 10 trials
# (evals/results/spikeA, 2026-12-01): the time from the start of the user's speech to the
# model's "interrupted" event, plus 50 ms of margin.
COMMIT_GRACE_MS = 294
READBACK_TTL_S = 120.0

# Decided by the S11 rule on the metered 5-minute call (evals/results/spikeA, 2026-12-01):
# the prompt totals were not non-decreasing and no turn's increase was within 10% of the
# audio estimate (0 of 19), so usage is read as "per_message". The series did grow steadily
# within each kind of turn, so both modes' cost bounds are recorded in docs/spike-results.md.
USAGE_MODE = "per_message"

# US dollars per million tokens, as published for gemini-3.8-live.
PRICES_USD_PER_M = {
    "audio_in": 3.0,
    "audio_out": 12.0,
    "text_in": 0.75,
    "text_out": 4.5,
}

ENV_PATH = Path(__file__).resolve().parents[2] / ".env"  # never a .env found in a parent directory
_TRUE_LIKE = {"1", "true", "yes"}
_FORBIDDEN_FLAGS = ("GOOGLE_GENAI_USE_ENTERPRISE", "GOOGLE_GENAI_USE_VERTEXAI")


def load_env() -> None:
    """Load the git-ignored .env file and refuse any cloud-backend flag.

    This project uses the Gemini Developer API with an AI Studio key only, so a
    flag that would switch the SDK to Agent Platform (Vertex) is an error, not a
    setting. Nothing here prints a value.
    """
    load_dotenv(ENV_PATH)
    for name in _FORBIDDEN_FLAGS:
        if os.environ.get(name, "").strip().lower() in _TRUE_LIKE:
            raise RuntimeError(
                f"{name} is set. This project uses the Gemini Developer API only; "
                "unset it so no Google Cloud credential is picked up."
            )
