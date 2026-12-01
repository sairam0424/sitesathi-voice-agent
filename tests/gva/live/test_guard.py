"""SessionGuard: no commit unless the read-back was heard and the technician answered."""

from gva.live.guard import Refusal, SessionGuard


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def make(ttl=120.0):
    clock = Clock()
    return SessionGuard(clock=clock, readback_ttl_s=ttl), clock


def heard(guard, draft="D-1"):
    guard.note_prepared(draft)
    guard.on_event("audio")
    guard.on_event("turn_complete")


def confirmed(guard, draft="D-1"):
    heard(guard, draft)
    guard.on_event("user_turn_end")


def reason(guard, draft="D-1"):
    result = guard.authorize_commit(draft)
    return result.reason if result else None


def test_no_commit_without_completed_readback():
    guard, _ = make()
    assert reason(guard) == "readback_not_heard"  # nothing prepared yet
    guard.note_prepared("D-1")
    assert reason(guard) == "readback_not_heard"
    guard.on_event("audio")  # audio alone, the turn is not complete
    assert reason(guard) == "readback_not_heard"
    assert reason(guard, "D-other") == "readback_not_heard"  # not the current draft
    assert isinstance(guard.authorize_commit("D-1"), Refusal)


def test_no_commit_without_user_turn_after_readback():
    guard, _ = make()
    heard(guard)
    assert reason(guard) == "awaiting_user_turn"
    guard.on_event("user_turn_end")
    assert guard.authorize_commit("D-1") is None


def test_interrupt_during_readback_requires_reread():
    guard, _ = make()
    guard.note_prepared("D-1")
    guard.on_event("audio")
    guard.on_event("interrupted")  # the technician cut the read-back off
    guard.on_event("turn_complete")  # the turn ends without any new audio
    guard.on_event("user_turn_end")  # a user turn now must not count as a yes
    assert reason(guard) == "readback_not_heard"

    confirmed(guard)  # the read-back is repeated and heard
    assert guard.authorize_commit("D-1") is None


def test_interrupt_after_confirm_keeps_state_and_bumps_epoch():
    guard, _ = make()
    confirmed(guard)
    before = guard.epoch
    guard.on_event("interrupted")
    assert guard.epoch == before + 1
    assert guard.epoch_changed_since(before) is True
    assert guard.authorize_commit("D-1") is None


def test_user_speech_start_bumps_epoch_without_resetting_readback():
    guard, _ = make()
    heard(guard)
    before = guard.epoch
    guard.on_event("user_speech_start")  # the technician's own yes begins like this
    assert guard.epoch == before + 1
    assert reason(guard) == "awaiting_user_turn"  # state untouched
    guard.on_event("user_turn_end")
    assert guard.authorize_commit("D-1") is None


def test_readback_expires_after_ttl():
    guard, clock = make(ttl=120.0)
    clock.now = 10.0
    confirmed(guard)  # heard at t = 10
    clock.now = 130.0
    assert guard.authorize_commit("D-1") is None  # exactly the limit is still fine
    clock.now = 130.1
    assert reason(guard) == "expired"


def test_turn_complete_without_audio_is_not_a_readback():
    guard, _ = make()
    guard.note_prepared("D-1")
    guard.on_event("turn_complete")  # the model's turn ended with no spoken read-back
    guard.on_event("user_turn_end")
    assert reason(guard) == "readback_not_heard"


def test_reset_readback_requires_new_audio_and_user_turn():
    guard, _ = make()
    confirmed(guard)
    guard.reset_readback("D-other")  # not the current draft: nothing changes
    assert guard.authorize_commit("D-1") is None

    guard.reset_readback("D-1")
    assert reason(guard) == "readback_not_heard"
    guard.on_event("user_turn_end")
    assert reason(guard) == "readback_not_heard"
    confirmed(guard)
    assert guard.authorize_commit("D-1") is None


def test_expired_readback_recovers_after_a_new_readback_and_a_new_answer():
    # After the 120 s limit the commit is refused with "read it back again". That must be possible
    # without preparing a new draft: a fresh read-back and a fresh answer make the old draft valid.
    guard, clock = make(ttl=120.0)
    confirmed(guard)
    clock.now = 200.0
    assert reason(guard) == "expired"

    guard.on_event("audio")
    guard.on_event("turn_complete")  # the read-back is heard again
    assert reason(guard) == "awaiting_user_turn"
    guard.on_event("user_turn_end")  # and answered
    assert guard.authorize_commit("D-1") is None
