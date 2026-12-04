"""The text-agent probe passes only for one saved CH-2 P2 work order, and records a failing call as an error."""

import asyncio

from gva import text_agent
from tools import text_agent_probe


def test_one_ch2_p2_row_passes():
    assert text_agent_probe.evaluate([{"asset_tag": "CH-2", "priority": "P2"}])


def test_no_row_two_rows_or_a_wrong_row_fail():
    assert not text_agent_probe.evaluate([])
    assert not text_agent_probe.evaluate([{"asset_tag": "CH-2", "priority": "P2"}] * 2)
    assert not text_agent_probe.evaluate([{"asset_tag": "AHU-3", "priority": "P2"}])
    assert not text_agent_probe.evaluate([{"asset_tag": "CH-2", "priority": "P1"}])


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
