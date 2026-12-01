"""The local MCP server and the text sibling: the same three tools as the voice agent."""

import inspect
import json

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from gva import mcp_server, text_agent
from gva.domain import seed, store
from gva.domain import tools as domain_tools
from gva.live.guard import SessionGuard

TOOLS = {"search_knowledge", "prepare_work_order", "commit_work_order"}


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "t.db"
    seed.build(str(path))
    return str(path)


def payload(result):
    """The tool's dict from a CallToolResult, however the server packaged it."""
    if result.structuredContent:
        return result.structuredContent.get("result", result.structuredContent)
    return json.loads(result.content[0].text)


async def listed(db):
    async with create_connected_server_and_client_session(
        mcp_server.build_mcp(db)._mcp_server
    ) as client:
        return {tool.name: tool for tool in (await client.list_tools()).tools}


async def test_mcp_lists_three_tools(db):
    assert set(await listed(db)) == TOOLS


async def test_tool_names_equal_across_voice_text_mcp(db):
    conn = store.connect(db)
    voice = set(domain_tools.make_tool_functions(conn, SessionGuard(), "s"))
    conn.close()
    sibling = text_agent.build_text_agent(db)
    try:
        text = {tool.name for tool in sibling.agent.tools}
    finally:
        sibling.conn.close()
    assert voice == text == set(await listed(db)) == TOOLS


async def test_tool_params_equal_except_mcp_confirmation_text(db):
    conn = store.connect(db)
    functions = domain_tools.make_tool_functions(conn, SessionGuard(), "s")
    expected = {
        name: list(inspect.signature(fn).parameters) for name, fn in functions.items()
    }
    conn.close()

    mcp_params = {
        name: list(tool.inputSchema["properties"])
        for name, tool in (await listed(db)).items()
    }
    assert mcp_params["commit_work_order"] == ["draft_id", "confirmation_text"]
    expected["commit_work_order"] = ["draft_id", "confirmation_text"]
    assert mcp_params == expected


async def test_mcp_commit_refused_without_confirmation_text(db):
    async with create_connected_server_and_client_session(
        mcp_server.build_mcp(db)._mcp_server
    ) as client:
        draft = payload(
            await client.call_tool(
                "prepare_work_order",
                {
                    "asset_tag": "CH-2",
                    "fault_summary_en": "low pressure alarm",
                    "priority": "P2",
                },
            )
        )
        assert draft["status"] == "ok"

        blank = payload(
            await client.call_tool(
                "commit_work_order",
                {"draft_id": draft["draft_id"], "confirmation_text": "   "},
            )
        )
        assert blank == {
            "status": "refused",
            "retryable": True,
            "message": "confirmation_text is required",
        }
        assert store.snapshot(store.connect(db))["work_orders"] == []

        done = payload(
            await client.call_tool(
                "commit_work_order",
                {"draft_id": draft["draft_id"], "confirmation_text": "yes, save it"},
            )
        )
        assert done["status"] == "committed" and done["wo_number"] == "WO-1001"


async def test_mcp_search_returns_cite(db):
    async with create_connected_server_and_client_session(
        mcp_server.build_mcp(db)._mcp_server
    ) as client:
        found = payload(
            await client.call_tool(
                "search_knowledge",
                {"query_en": "low pressure alarm chiller", "asset_tag": "CH-2"},
            )
        )
    assert found["status"] == "ok" and found["hits"][0]["cite"] == "MAN-1.1"


def test_text_agent_tools_have_no_behavior(db):
    sibling = text_agent.build_text_agent(db)
    try:
        assert {t.name for t in sibling.agent.tools} == TOOLS
        assert all(
            t.behavior is None for t in sibling.agent.tools
        )  # behavior is Live-only
        assert sibling.agent.model == text_agent.TEXT_MODEL == "gemini-3.8-flash"
        assert (
            "one character at a time" not in sibling.agent.instruction
        )  # the audio-only rules are gone
    finally:
        sibling.conn.close()
