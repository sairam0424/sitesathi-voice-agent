"""Start the MCP server on a loopback port and talk to it over real HTTP.

    uv run python -m tools.mcp_http_probe --out evals/results/mcp-http

The offline tests only exercise the MCP server in process. This probe starts `gva.mcp_server` as a
subprocess against a throwaway, freshly seeded database, connects with the MCP SDK's streamable-HTTP
client, and records what came back. It calls no model and touches no real database. The server is
always stopped before the probe returns.
"""

import argparse
import asyncio
import json
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from tools import provenance

EXPECTED_TOOLS = ("commit_work_order", "prepare_work_order", "search_knowledge")
STARTUP_SECONDS = 20.0
OBSERVE_TIMEOUT_S = 60.0


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def tool_result(result) -> dict:
    """The JSON a tool returned: structured content when present, else the first text block."""
    if getattr(result, "structuredContent", None):
        content = result.structuredContent
        return (
            content.get("result", content)
            if isinstance(content, dict)
            else {"value": content}
        )
    for block in result.content:
        text = getattr(block, "text", None)
        if text:
            return json.loads(text)
    return {}


def evaluate(observed: dict) -> dict[str, bool]:
    """The probe's pass/fail checks, from what was observed over HTTP."""
    return {
        "lists_the_three_tools": tuple(sorted(observed["tools"])) == EXPECTED_TOOLS,
        "search_returns_hits": bool(observed["search"].get("hits")),
        "prepare_returns_a_draft": observed["prepare"].get("status") == "ok"
        and "draft_id" in observed["prepare"],
        "blank_confirmation_refused": observed["commit_blank"].get("status")
        == "refused",
        "no_row_after_refusal": observed["rows_after_refusal"] == 0,
        "confirmed_commit_saves": observed["commit_confirmed"].get("status")
        in ("committed", "already_committed"),
        "one_row_after_commit": observed["rows_after_commit"] == 1,
    }


def _rows(db_path: str) -> int:
    import sqlite3

    with sqlite3.connect(db_path) as conn:
        return conn.execute("SELECT COUNT(*) FROM work_orders").fetchone()[0]


async def _wait_until_listening(port: int, server: subprocess.Popen) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + STARTUP_SECONDS
    while loop.time() < deadline:
        if server.poll() is not None:
            raise RuntimeError(
                f"the MCP server exited early with code {server.returncode}"
            )
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return
        except OSError:
            await asyncio.sleep(0.25)
    raise RuntimeError("the MCP server did not start listening in time")


async def _drive(session: ClientSession, db_path: str) -> dict:
    await session.initialize()
    tools = [tool.name for tool in (await session.list_tools()).tools]
    search = tool_result(
        await session.call_tool(
            "search_knowledge",
            {"query_en": "low pressure alarm chiller", "asset_tag": "CH-2"},
        )
    )
    prepare = tool_result(
        await session.call_tool(
            "prepare_work_order",
            {"asset_tag": "CH-2", "fault_summary_en": "low pressure alarm", "priority": "P2"},
        )
    )
    draft_id = prepare.get("draft_id", "")
    blank = tool_result(
        await session.call_tool("commit_work_order", {"draft_id": draft_id, "confirmation_text": "  "})
    )
    rows_after_refusal = _rows(db_path)
    confirmed = tool_result(
        await session.call_tool("commit_work_order", {"draft_id": draft_id, "confirmation_text": "yes"})
    )
    rows_after_commit = _rows(db_path)
    return {
        "tools": tools,
        "search": search,
        "prepare": prepare,
        "commit_blank": blank,
        "rows_after_refusal": rows_after_refusal,
        "commit_confirmed": confirmed,
        "rows_after_commit": rows_after_commit,
    }


async def observe(port: int, db_path: str) -> dict:
    url = f"http://127.0.0.1:{port}/mcp"
    async with streamablehttp_client(url) as (read, write, _), ClientSession(read, write) as session:
        return await _drive(session, db_path)


def _seed_database(db_path: str) -> None:
    subprocess.run(
        [sys.executable, "-m", "gva.domain.seed", "--db", db_path, "--reset"],
        check=True,
        capture_output=True,
    )


def _start_server(port: int, db_path: str) -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, "-m", "gva.mcp_server", "--host", "127.0.0.1", "--port", str(port), "--db", db_path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _stop_server(server: subprocess.Popen) -> None:
    server.terminate()
    try:
        server.wait(timeout=10)
    except subprocess.TimeoutExpired:
        server.kill()
        server.wait()


async def run_probe() -> dict:
    port = free_port()
    with tempfile.TemporaryDirectory(prefix="mcp-probe-") as tmp:
        db_path = str(Path(tmp) / "probe.db")
        await asyncio.to_thread(_seed_database, db_path)
        server = await asyncio.to_thread(_start_server, port, db_path)
        try:
            await _wait_until_listening(port, server)
            observed = await asyncio.wait_for(observe(port, db_path), OBSERVE_TIMEOUT_S)
        finally:
            await asyncio.to_thread(_stop_server, server)
    checks = evaluate(observed)
    return {
        "schema": 1,
        "suite": "mcp_http_probe",
        "transport": "streamable-http on 127.0.0.1 (loopback), throwaway database",
        "checks": checks,
        "passed": all(checks.values()),
        "observed": observed,
        "url": f"http://127.0.0.1:{port}/mcp",
        **provenance.stamp("mcp"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tools.mcp_http_probe")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    summary = asyncio.run(run_probe())
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    failed = [name for name, ok in summary["checks"].items() if not ok]
    print("mcp http probe:", "passed" if summary["passed"] else f"FAILED {failed}")
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
