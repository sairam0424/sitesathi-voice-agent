"""The synthetic CMMS store: knowledge search, drafts, confirmation, idempotent commit.

One module-level re-entrant lock guards every function, so a connection opened with
check_same_thread=False can be shared safely between the event loop and worker threads.
The invariant is one work order per draft id, enforced by UNIQUE(draft_id) in the schema
and not by an application-level check.
"""

import re
import sqlite3
import threading
import uuid
from collections.abc import Callable
from functools import wraps
from typing import Any, Literal

from gva.tags import normalize_asset_tag

_LOCK = threading.RLock()
PRIORITIES = ("P1", "P2", "P3")
VIA_VALUES = ("voice", "text", "mcp")
_TOKEN = re.compile(r"[A-Za-z0-9]+")

_SEARCH_ALL = (
    "SELECT d.cite, d.title, d.body FROM kb_fts JOIN kb_docs d USING (cite) "
    "WHERE kb_fts MATCH ? ORDER BY bm25(kb_fts) LIMIT ?"
)
_SEARCH_FAMILY = (
    "SELECT d.cite, d.title, d.body FROM kb_fts JOIN kb_docs d USING (cite) "
    "WHERE kb_fts MATCH ? AND (d.family = ? OR d.family = '') "
    "ORDER BY bm25(kb_fts) LIMIT ?"
)


def locked(function: Callable) -> Callable:
    @wraps(function)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        with _LOCK:
            return function(*args, **kwargs)

    return wrapper


def _result(status: str, *, retryable: bool = False, message: str = "", **extra: Any) -> dict:
    return {"status": status, "retryable": retryable, "message": message, **extra}


def wo_number(wo_id: int) -> str:
    return f"WO-{1000 + wo_id}"


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _family_of(conn: sqlite3.Connection, tag: str) -> str | None:
    row = conn.execute("SELECT family FROM assets WHERE tag = ?", (tag,)).fetchone()
    return row["family"] if row else None


@locked
def search_knowledge(conn: sqlite3.Connection, query: str, asset_tag: str = "", k: int = 3) -> dict:
    tokens = _TOKEN.findall(query or "")
    if not tokens:
        return _result("no_hits", message="No usable words in the query.", hits=[])
    match = " OR ".join(f'"{token}"' for token in tokens)

    family = _family_of(conn, normalize_asset_tag(asset_tag)) if asset_tag else None
    rows = conn.execute(_SEARCH_FAMILY, (match, family, k)).fetchall() if family else []
    if not rows:
        rows = conn.execute(_SEARCH_ALL, (match, k)).fetchall()
    if not rows:
        return _result("no_hits", message="No matching documents.", hits=[])
    hits = [{"cite": r["cite"], "title": r["title"], "text": r["body"]} for r in rows]
    return _result("ok", message=f"{len(hits)} documents found.", hits=hits)


@locked
def prepare_work_order(
    conn: sqlite3.Connection,
    session_id: str,
    asset_tag: str,
    fault_summary_en: str,
    priority: str,
) -> dict:
    tag = normalize_asset_tag(asset_tag)
    if _family_of(conn, tag) is None:
        return _result(
            "unknown_asset",
            retryable=True,
            message=f"No asset {asset_tag!r}. Ask the technician to repeat the tag.",
        )
    if priority not in PRIORITIES:
        return _result(
            "invalid_priority",
            retryable=True,
            message="Priority must be P1, P2 or P3. Ask the technician which one.",
        )

    open_row = conn.execute(
        "SELECT wo_id FROM work_orders WHERE session_id = ? AND asset_tag = ? AND status = 'OPEN'",
        (session_id, tag),
    ).fetchone()
    if open_row:
        number = wo_number(open_row["wo_id"])
        return _result(
            "duplicate",
            message=f"{tag} already has open work order {number} in this session.",
            duplicate_of=number,
        )

    draft = conn.execute(
        "SELECT draft_id FROM drafts WHERE session_id = ? AND asset_tag = ? AND status = 'DRAFT'",
        (session_id, tag),
    ).fetchone()
    if draft:
        draft_id = draft["draft_id"]
        conn.execute(
            "UPDATE drafts SET fault_summary_en = ?, priority = ?, confirmed = 0, "
            "confirmed_via = NULL WHERE draft_id = ?",
            (fault_summary_en, priority, draft_id),
        )
    else:
        draft_id = "D-" + uuid.uuid4().hex[:8]
        conn.execute(
            "INSERT INTO drafts (draft_id, session_id, asset_tag, fault_summary_en, "
            "priority, status) VALUES (?, ?, ?, ?, ?, 'DRAFT')",
            (draft_id, session_id, tag, fault_summary_en, priority),
        )
    conn.commit()
    readback = f"{tag}: {fault_summary_en}, priority {priority}. Shall I save it?"
    return _result("ok", message="Draft ready.", draft_id=draft_id, readback=readback)


@locked
def confirm_draft(
    conn: sqlite3.Connection, draft_id: str, via: Literal["voice", "text", "mcp"]
) -> dict:
    if via not in VIA_VALUES:
        raise ValueError(f"via must be one of {VIA_VALUES}")
    cursor = conn.execute(
        "UPDATE drafts SET confirmed = 1, confirmed_via = ? WHERE draft_id = ?",
        (via, draft_id),
    )
    conn.commit()
    if cursor.rowcount == 0:
        return _result("unknown_draft", message=f"No draft {draft_id}.")
    return _result("ok", message="Draft confirmed.")


@locked
def commit_work_order(conn: sqlite3.Connection, draft_id: str) -> dict:
    draft = conn.execute("SELECT * FROM drafts WHERE draft_id = ?", (draft_id,)).fetchone()
    if draft is None:
        return _result("unknown_draft", message=f"No draft {draft_id}.")
    if not draft["confirmed"]:
        return _result(
            "refused",
            retryable=True,
            message="The technician has not confirmed this draft.",
        )

    cursor = conn.execute(
        "INSERT INTO work_orders (draft_id, session_id, asset_tag, fault_summary_en, "
        "priority, status) VALUES (?, ?, ?, ?, ?, 'OPEN') ON CONFLICT(draft_id) DO NOTHING",
        (
            draft_id,
            draft["session_id"],
            draft["asset_tag"],
            draft["fault_summary_en"],
            draft["priority"],
        ),
    )
    inserted = cursor.rowcount > 0
    row = conn.execute(
        "SELECT wo_id FROM work_orders WHERE draft_id = ?", (draft_id,)
    ).fetchone()
    conn.execute("UPDATE drafts SET status = 'COMMITTED' WHERE draft_id = ?", (draft_id,))
    conn.commit()

    number = wo_number(row["wo_id"])
    if inserted:
        return _result("committed", message=f"Saved as {number}.", wo_number=number)
    return _result(
        "already_committed", message=f"Already saved as {number}.", wo_number=number
    )


@locked
def snapshot(conn: sqlite3.Connection) -> dict:
    """Both tables as plain data, for scoring and invariant checks."""
    return {
        "work_orders": [dict(r) for r in conn.execute("SELECT * FROM work_orders ORDER BY wo_id")],
        "drafts": [dict(r) for r in conn.execute("SELECT * FROM drafts ORDER BY rowid")],
    }


@locked
def list_work_orders(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        "SELECT wo_id, asset_tag, fault_summary_en, priority, status FROM work_orders "
        "ORDER BY wo_id"
    )
    return [
        {
            "wo_number": wo_number(r["wo_id"]),
            "asset_tag": r["asset_tag"],
            "fault_summary_en": r["fault_summary_en"],
            "priority": r["priority"],
            "status": r["status"],
        }
        for r in rows
    ]
