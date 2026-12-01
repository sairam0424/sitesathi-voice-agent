"""A local MCP server exposing the same three tools, for clients such as Gemini Enterprise.

    uv run python -m gva.mcp_server --host 127.0.0.1 --port 8766 --db data/demo.db

It listens on a loopback address, so Google's hosted services cannot reach it; registering it
anywhere is a separate step that this project documents but does not take. There is no
read-back gate on this path: the caller is a language-model client that supplies the
technician's confirmation words, and the server cannot verify them. The only check is that
those words are not blank.
"""

import argparse
import sys

from mcp.server.fastmcp import FastMCP

from gva.domain import store
from gva.domain.tools import make_tool_functions

REFUSED_BLANK = {
    "status": "refused",
    "retryable": True,
    "message": "confirmation_text is required",
}


class NoopGate:
    """The gate protocol with no gate: nothing is refused and nothing can cancel a commit."""

    epoch = 0

    def note_prepared(self, draft_id: str) -> None:
        return None

    def authorize_commit(self, draft_id: str) -> None:
        return None

    def reset_readback(self, draft_id: str) -> None:
        return None

    def epoch_changed_since(self, epoch0: int) -> bool:
        return False


def build_mcp(db_path: str, host: str = "127.0.0.1", port: int = 8766) -> FastMCP:
    conn = store.connect(db_path)
    functions = make_tool_functions(conn, NoopGate(), "mcp", via="mcp")
    mcp = FastMCP("sitesathi", host=host, port=port)

    async def commit_work_order(draft_id: str, confirmation_text: str) -> dict:
        """Save a draft work order after the technician confirmed it.

        Args:
            draft_id: The draft id returned by prepare_work_order.
            confirmation_text: The technician's own words confirming the work order.
        """
        if not confirmation_text.strip():
            return dict(REFUSED_BLANK)
        return await functions["commit_work_order"](draft_id)

    mcp.add_tool(functions["search_knowledge"], name="search_knowledge")
    mcp.add_tool(functions["prepare_work_order"], name="prepare_work_order")
    mcp.add_tool(commit_work_order, name="commit_work_order")
    return mcp


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m gva.mcp_server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--db", default="data/demo.db")
    args = parser.parse_args(argv)
    build_mcp(args.db, args.host, args.port).run(transport="streamable-http")
    return 0


if __name__ == "__main__":
    sys.exit(main())
