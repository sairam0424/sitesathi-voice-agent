"""The three tools the voice agent may call, and the prompt that tells it how to use them.

Each tool is a plain `async def` with an `Args:` docstring: ADK builds the function
declaration from the signature and that docstring. The functions call the synchronous
store directly because every call is short. An exception never reaches the model as
text: a fixed, retryable error result is returned and the detail is logged here.
"""

import asyncio
import logging
import re
import sqlite3
from collections.abc import Awaitable, Callable
from functools import wraps
from pathlib import Path
from typing import Any, Literal, Protocol

from gva import config
from gva.domain import store

LOGGER = logging.getLogger(__name__)
PROMPT_PATH = Path(__file__).with_name("prompt.md")
TOOL_ERRORS = (sqlite3.Error, ValueError, KeyError, TypeError, RuntimeError, OSError)
ERROR_MESSAGE = "The work-order system had a problem. Tell the technician and try once more."
CANCELLED_MESSAGE = (
    "Interrupted before saving. Read the work order back again and ask for a yes."
)

_AUDIO_BLOCK = re.compile(r"<!-- AUDIO-ONLY -->.*?<!-- /AUDIO-ONLY -->\n?", re.DOTALL)
_MARKER = re.compile(r"<!-- /?AUDIO-ONLY -->\n?")
_LANGUAGE_LINE = re.compile(r"^LANGUAGE:.*$", re.MULTILINE)


class Gate(Protocol):
    """What the tools need from a SessionGuard."""

    epoch: int

    def note_prepared(self, draft_id: str) -> None: ...

    def authorize_commit(self, draft_id: str) -> Any: ...

    def reset_readback(self, draft_id: str) -> None: ...

    def epoch_changed_since(self, epoch0: int) -> bool: ...


def load_prompt(audio: bool = True, language_rule: str | None = None) -> str:
    """The prompt text. `audio=False` drops the voice-only blocks (the markers always go);
    `language_rule` replaces the LANGUAGE line."""
    text = PROMPT_PATH.read_text(encoding="utf-8")
    text = _MARKER.sub("", text) if audio else _AUDIO_BLOCK.sub("", text)
    if language_rule is not None:
        text = _LANGUAGE_LINE.sub(lambda _match: language_rule, text, count=1)
    return text.strip() + "\n"


def _error_result() -> dict:
    return {"status": "error", "retryable": True, "message": ERROR_MESSAGE}


def _safe(function: Callable[..., Awaitable[dict]]) -> Callable[..., Awaitable[dict]]:
    """Turn a store exception into a fixed error result and log the detail."""

    @wraps(function)
    async def wrapper(*args: Any, **kwargs: Any) -> dict:
        try:
            return await function(*args, **kwargs)
        except TOOL_ERRORS:
            LOGGER.exception("tool %s failed", function.__name__)
            return _error_result()

    return wrapper


def make_tool_functions(
    conn: sqlite3.Connection,
    gate: Gate,
    session_id: str,
    via: Literal["voice", "text", "mcp"] = "voice",
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> dict[str, Callable]:
    """Exactly three async functions bound to one connection, guard and session."""

    @_safe
    async def search_knowledge(query_en: str, asset_tag: str = "") -> dict:
        """Search the equipment knowledge base for manual pages, tickets and runbooks.

        Args:
            query_en: Keywords in English, for example "low pressure alarm chiller".
            asset_tag: The equipment tag if known, for example CH-2.
        """
        return store.search_knowledge(conn, query_en, asset_tag)

    @_safe
    async def prepare_work_order(
        asset_tag: str, fault_summary_en: str, priority: str
    ) -> dict:
        """Prepare a draft work order. It is not saved until it is confirmed and committed.

        Args:
            asset_tag: The equipment tag, for example CH-2.
            fault_summary_en: A short English summary of the fault.
            priority: P1, P2 or P3.
        """
        result = store.prepare_work_order(
            conn, session_id, asset_tag, fault_summary_en, priority
        )
        if result["status"] == "ok":
            gate.note_prepared(result["draft_id"])
        return result

    @_safe
    async def commit_work_order(draft_id: str) -> dict:
        """Save a draft work order after the technician said yes to the read-back.

        Args:
            draft_id: The draft id returned by prepare_work_order.
        """
        epoch0 = gate.epoch
        refusal = gate.authorize_commit(draft_id)
        if refusal is not None:
            return {
                "status": "refused",
                "retryable": True,
                "reason": refusal.reason,
                "message": refusal.message,
            }
        await sleep(config.COMMIT_GRACE_MS / 1000)
        if gate.epoch_changed_since(epoch0):
            gate.reset_readback(draft_id)
            return {"status": "cancelled", "retryable": True, "message": CANCELLED_MESSAGE}
        store.confirm_draft(conn, draft_id, via)
        return store.commit_work_order(conn, draft_id)

    return {
        "search_knowledge": search_knowledge,
        "prepare_work_order": prepare_work_order,
        "commit_work_order": commit_work_order,
    }
