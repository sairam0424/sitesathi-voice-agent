"""Time to first audio, per turn, split into turns with and without a tool call.

The anchor is the moment the technician's speech ended: the arrival time of the
user_turn_end frame minus the offset the client reports (its own gate delay).
"""

from gva.stats import summarize

GROUPS = ("no_tool", "tool")


def _empty_group() -> dict:
    return {"n": 0, "p50_ms": None, "p95_ms": None, "indicative": True}


class LatencyTracker:
    def __init__(self) -> None:
        self._anchor: float | None = None
        self._first_audio_ms: float | None = None
        self._tool_seen = False
        self._samples: dict[str, list[float]] = {name: [] for name in GROUPS}

    def on_user_turn_end(self, arrival_t: float, offset_ms: float) -> None:
        self._anchor = arrival_t - offset_ms / 1000
        self._first_audio_ms = None
        self._tool_seen = False

    def on_tool_call(self) -> None:
        if self._anchor is not None:
            self._tool_seen = True

    def on_audio(self, t: float) -> dict | None:
        """The latency frame for the first audio after the anchor, else None."""
        if self._anchor is None or self._first_audio_ms is not None:
            return None
        self._first_audio_ms = (t - self._anchor) * 1000
        return {
            "type": "latency",
            "last_ms": self._first_audio_ms,
            "with_tool": self._tool_seen,
            "groups": self.groups(),
        }

    def on_turn_complete(self) -> None:
        """File the turn in its final group (a late tool call makes it a tool turn)."""
        if self._anchor is not None and self._first_audio_ms is not None:
            name = "tool" if self._tool_seen else "no_tool"
            self._samples[name].append(self._first_audio_ms)
        self._anchor = None
        self._first_audio_ms = None
        self._tool_seen = False

    def groups(self) -> dict[str, dict]:
        out = {}
        for name in GROUPS:
            samples = self._samples[name]
            if not samples:
                out[name] = _empty_group()
                continue
            stats = summarize(samples)
            out[name] = {
                "n": stats["n"],
                "p50_ms": stats["p50"],
                "p95_ms": stats["p95"],
                "min_ms": stats["min"],
                "max_ms": stats["max"],
                "indicative": stats["indicative"],
            }
        return out
