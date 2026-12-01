"""The spike stub tools: prepare and commit, and the two deliberately slow tools."""

import inspect

from evals import stub_tools
from evals.stub_tools import StubBackend


async def test_prepare_then_commit_appends_one_row():
    backend = StubBackend()
    prepared = await backend.prepare_fault("CH-2", "low pressure", "P2")
    assert prepared["status"] == "ok" and prepared["draft_id"].startswith("D-")
    assert backend.snapshot()["work_orders"] == []  # a draft is not a work order

    committed = await backend.commit_fault(prepared["draft_id"])
    assert committed == {"status": "committed", "wo_id": 1}
    row = backend.snapshot()["work_orders"][0]
    assert (row["asset_tag"], row["priority"], row["status"]) == ("CH-2", "P2", "OPEN")
    assert (await backend.commit_fault("D-unknown"))["status"] == "unknown_draft"


async def test_slow_tools_wait_then_answer(monkeypatch):
    slept = []

    async def fake_sleep(seconds):
        slept.append(seconds)

    monkeypatch.setattr(stub_tools.asyncio, "sleep", fake_sleep)
    backend = StubBackend()

    lookup = await backend.slow_lookup("low pressure")
    assert lookup["status"] == "ok" and lookup["hits"]
    assert backend.snapshot()["work_orders"] == []

    written = await backend.slow_write("CH-2", "low pressure", "P2")
    assert written["status"] == "ok"
    assert slept == [stub_tools.SLOW_LOOKUP_S, stub_tools.SLOW_WRITE_S] == [3.0, 4.0]
    assert len(backend.snapshot()["work_orders"]) == 1  # the write lands after the wait


def test_every_tool_has_an_args_docstring_and_the_registry_names_match():
    backend = StubBackend()
    tools = backend.all_tools()
    assert set(tools) == {"log_fault", "prepare_fault", "commit_fault", "slow_lookup", "slow_write"}
    for name, function in tools.items():
        assert "Args:" in inspect.getdoc(function), name
    assert backend.tools() == {"log_fault": backend.log_fault}
