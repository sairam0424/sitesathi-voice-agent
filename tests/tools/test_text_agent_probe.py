"""The text-agent probe passes only for a reply plus one saved CH-2 P2 work order, records the model that
actually ran, and records a failing call as an error."""

import asyncio

from gva import text_agent
from tools import text_agent_probe

ROW = {"asset_tag": "CH-2", "priority": "P2"}


def test_a_reply_and_one_ch2_p2_row_pass():
    assert text_agent_probe.evaluate([ROW], "Shall I save it?")


def test_no_row_two_rows_or_a_wrong_row_fail():
    assert not text_agent_probe.evaluate([], "reply")
    assert not text_agent_probe.evaluate([ROW] * 2, "reply")
    assert not text_agent_probe.evaluate(
        [{"asset_tag": "AHU-3", "priority": "P2"}], "reply"
    )
    assert not text_agent_probe.evaluate(
        [{"asset_tag": "CH-2", "priority": "P1"}], "reply"
    )


def test_an_empty_first_reply_fails_like_the_live_test():
    assert not text_agent_probe.evaluate([ROW], "")
    assert not text_agent_probe.evaluate([ROW], None)


def test_a_failing_model_call_is_recorded_not_raised(monkeypatch):
    async def boom(sibling, text):
        raise RuntimeError("503 UNAVAILABLE")

    # registers the current value so that teardown restores it after the probe overrides it
    monkeypatch.setattr(text_agent, "TEXT_MODEL", text_agent.TEXT_MODEL)
    monkeypatch.setattr(text_agent, "run_text_turn", boom)
    summary = asyncio.run(text_agent_probe.run_probe("gemini-test-model"))
    assert summary["passed"] is False
    assert summary["error"].startswith("RuntimeError")
    assert summary["model"] == "gemini-test-model"


def test_the_model_that_ran_is_read_from_the_agent_not_echoed(monkeypatch):
    seen = {}

    async def fake_turn(sibling, text):
        seen["model"] = sibling.agent.model
        return "reply"

    monkeypatch.setattr(text_agent, "TEXT_MODEL", text_agent.TEXT_MODEL)
    monkeypatch.setattr(text_agent, "run_text_turn", fake_turn)
    summary = asyncio.run(text_agent_probe.run_probe("gemini-test-model"))
    assert summary["model_used"] == seen["model"] == "gemini-test-model"


def test_the_module_constant_is_restored_after_a_probe(monkeypatch):
    async def fake_turn(sibling, text):
        return "reply"

    original = text_agent.TEXT_MODEL
    monkeypatch.setattr(text_agent, "run_text_turn", fake_turn)
    asyncio.run(text_agent_probe.run_probe("gemini-test-model"))
    assert text_agent.TEXT_MODEL == original
