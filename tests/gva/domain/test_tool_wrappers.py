"""The guarded commit tool and the error wrapper around every tool function."""

import pytest

from gva import config
from gva.agent import wrap_tools
from gva.domain import seed, store
from gva.domain import tools as domain_tools
from gva.live.guard import SessionGuard
from gva.live.runconfig import PRODUCT_SETTINGS


@pytest.fixture
def conn(tmp_path):
    path = tmp_path / "t.db"
    seed.build(str(path))
    connection = store.connect(str(path))
    yield connection
    connection.close()


async def no_sleep(_seconds):
    return None


async def prepared_draft(functions, guard):
    result = await functions["prepare_work_order"]("CH-2", "low pressure alarm", "P2")
    assert result["status"] == "ok"
    guard.on_event("audio")
    guard.on_event("turn_complete")
    guard.on_event("user_turn_end")
    return result["draft_id"]


async def test_commit_cancelled_when_epoch_changes_during_grace(conn):
    guard = SessionGuard()

    async def interrupting_sleep(_seconds):
        guard.on_event(
            "user_speech_start"
        )  # the technician speaks during the grace wait

    functions = domain_tools.make_tool_functions(
        conn, guard, "s1", sleep=interrupting_sleep
    )
    draft = await prepared_draft(functions, guard)

    result = await functions["commit_work_order"](draft)

    assert result["status"] == "cancelled" and result["retryable"] is True
    assert "Read the work order back again" in result["message"]
    assert store.snapshot(conn)["work_orders"] == []
    assert guard.authorize_commit(draft).reason == "readback_not_heard"


async def test_commit_proceeds_when_no_interrupt_during_grace(conn):
    guard = SessionGuard()
    waited = []

    async def recording_sleep(seconds):
        waited.append(seconds)

    functions = domain_tools.make_tool_functions(
        conn, guard, "s1", via="text", sleep=recording_sleep
    )
    draft = await prepared_draft(functions, guard)

    result = await functions["commit_work_order"](draft)

    assert result["status"] == "committed" and result["wo_number"] == "WO-1001"
    assert waited == [config.COMMIT_GRACE_MS / 1000]
    assert store.snapshot(conn)["drafts"][0]["confirmed_via"] == "text"
    # A retry after success is the idempotent path, not a second row.
    again = await functions["commit_work_order"](draft)
    assert again["status"] == "already_committed"

    other = domain_tools.make_tool_functions(conn, SessionGuard(), "s2", sleep=no_sleep)
    refused = await other["commit_work_order"](draft)
    assert refused["status"] == "refused" and refused["retryable"] is True
    assert refused["reason"] == "readback_not_heard"


async def test_tool_results_never_empty(conn):
    guard = SessionGuard()
    functions = domain_tools.make_tool_functions(conn, guard, "s1", sleep=no_sleep)
    found = await functions["search_knowledge"]("low pressure")
    assert found and found["status"] == "ok"

    # Put the guard in the confirmed state for D-1 so the commit reaches the store.
    guard.note_prepared("D-1")
    for event in ("audio", "turn_complete", "user_turn_end"):
        guard.on_event(event)

    conn.close()  # every store call now raises
    calls = [
        functions["search_knowledge"]("leak"),
        functions["prepare_work_order"]("CH-2", "x", "P2"),
        functions["commit_work_order"]("D-1"),
    ]
    for call in calls:
        result = await call
        assert result["status"] == "error" and result["retryable"] is True
        assert result["message"]
        assert (
            "closed database" not in result["message"].lower()
        )  # never the exception text


def test_tool_behavior_matches_decision(conn):
    functions = domain_tools.make_tool_functions(
        conn, SessionGuard(), "s1", sleep=no_sleep
    )
    wrapped = {t.name: t for t in wrap_tools(functions, config.SEARCH_TOOL_BEHAVIOR)}
    assert wrapped["prepare_work_order"].behavior.name == "BLOCKING"
    assert wrapped["commit_work_order"].behavior.name == "BLOCKING"
    assert wrapped["search_knowledge"].behavior.name == config.SEARCH_TOOL_BEHAVIOR
    assert PRODUCT_SETTINGS.search_behavior == config.SEARCH_TOOL_BEHAVIOR
