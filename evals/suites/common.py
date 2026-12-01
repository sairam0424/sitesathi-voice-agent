"""Pieces shared by the evaluation suites: the run context and the rate-limit abort."""

from dataclasses import dataclass

from evals.runlog import RunLog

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
