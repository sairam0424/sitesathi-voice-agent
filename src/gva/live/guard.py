"""The read-back gate: no work order is saved until the server has seen the model's read-back
audio end and then a technician turn end. It cannot know the browser finished playing the
audio, and it does not understand what the technician said.

The guard watches events from both directions (model audio and turn ends, the
technician's speech starts and turn ends) and answers one question, "may this draft be
committed now?". It also counts interruptions (`epoch`) so the commit tool can notice
that the technician spoke during its short grace wait.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Literal

from gva import config

EventKind = Literal[
    "audio", "interrupted", "user_speech_start", "turn_complete", "user_turn_end"
]
REASON_NOT_HEARD = "readback_not_heard"
REASON_AWAITING = "awaiting_user_turn"
REASON_EXPIRED = "expired"


@dataclass(frozen=True)
class Refusal:
    reason: Literal["readback_not_heard", "awaiting_user_turn", "expired"]
    message: str


class _State(Enum):
    AWAIT = "await"  # the read-back audio and its turn end have not been seen
    HEARD = "heard"  # read-back audio and turn end seen; waiting for the technician's turn
    CONFIRMED = "confirmed"  # the technician has answered


class SessionGuard:
    """Tracks one current draft through AWAIT, HEARD and CONFIRMED."""

    def __init__(
        self,
        clock: Callable[[], float] = time.monotonic,
        readback_ttl_s: float = config.READBACK_TTL_S,
    ) -> None:
        self._clock = clock
        self._ttl = readback_ttl_s
        self.epoch = 0
        self._draft: str | None = None
        self._state = _State.AWAIT
        self._audio_seen = False
        self._heard_at = 0.0

    def note_prepared(self, draft_id: str) -> None:
        self._draft = draft_id
        self._state = _State.AWAIT
        self._audio_seen = False

    def reset_readback(self, draft_id: str) -> None:
        """Require a fresh read-back and a fresh answer for the current draft."""
        if draft_id == self._draft:
            self._state = _State.AWAIT
            self._audio_seen = False

    def epoch_changed_since(self, epoch0: int) -> bool:
        return self.epoch != epoch0

    def on_event(self, kind: EventKind) -> None:
        if kind == "user_speech_start":
            self.epoch += 1  # the technician's own yes starts this way: no state change
        elif kind == "interrupted":
            self.epoch += 1
            if self._state in (_State.AWAIT, _State.HEARD):
                self._state = _State.AWAIT
                self._audio_seen = False
        elif kind == "audio":
            if self._state is _State.AWAIT:
                self._audio_seen = True
        elif kind == "turn_complete":
            if self._state is _State.AWAIT and self._audio_seen:
                self._state = _State.HEARD
                self._heard_at = self._clock()
        elif kind == "user_turn_end" and self._state is _State.HEARD:
            self._state = _State.CONFIRMED

    def authorize_commit(self, draft_id: str) -> Refusal | None:
        """None when the draft may be saved. A success is not consumed: the commit is
        idempotent, so a retry after success returns the same work order."""
        if draft_id != self._draft or self._state is _State.AWAIT:
            return Refusal(
                REASON_NOT_HEARD,
                "Read the work order back to the technician and wait for a yes before saving.",
            )
        if self._state is _State.HEARD:
            return Refusal(
                REASON_AWAITING, "Wait for the technician's answer before saving."
            )
        if self._clock() - self._heard_at > self._ttl:
            # The refusal tells the model to read back again, so the guard must be ready for
            # that: wait for fresh read-back audio and a fresh answer (no new draft is needed).
            self._state = _State.AWAIT
            self._audio_seen = False
            return Refusal(
                REASON_EXPIRED,
                "The read-back is stale. Read the work order back again and ask for a yes.",
            )
        return None
