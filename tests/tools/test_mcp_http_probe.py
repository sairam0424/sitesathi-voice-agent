"""The MCP HTTP probe judges what came back over HTTP, and the whole probe passes against the real server."""

import asyncio

from tools import mcp_http_probe

GOOD = {
    "tools": ["search_knowledge", "prepare_work_order", "commit_work_order"],
    "search": {"hits": [{"cite_id": "MAN-1.1"}]},
    "prepare": {"status": "ok", "draft_id": "d1"},
    "commit_blank": {"status": "refused"},
    "rows_after_refusal": 0,
    "commit_confirmed": {"status": "committed"},
    "rows_after_commit": 1,
}


def test_a_good_observation_passes_every_check():
    assert all(mcp_http_probe.evaluate(GOOD).values())


def test_accepting_a_blank_confirmation_fails_the_probe():
    bad = {**GOOD, "commit_blank": {"status": "committed"}, "rows_after_refusal": 1}
    checks = mcp_http_probe.evaluate(bad)
    assert not checks["blank_confirmation_refused"]
    assert not checks["no_row_after_refusal"]


def test_a_missing_tool_fails_the_probe():
    bad = {**GOOD, "tools": ["search_knowledge", "prepare_work_order"]}
    assert not mcp_http_probe.evaluate(bad)["lists_the_three_tools"]


def test_the_probe_passes_against_the_real_server_over_http():
    summary = asyncio.run(mcp_http_probe.run_probe())
    assert summary["passed"], summary["checks"]
