"""check_invariants: one open work order per draft, and no committed draft without one."""

import sqlite3

from evals.scoring import check_invariants

LOOSE_SCHEMA = """
CREATE TABLE drafts (draft_id TEXT PRIMARY KEY, session_id TEXT, asset_tag TEXT,
    fault_summary_en TEXT, priority TEXT, status TEXT, confirmed INTEGER, confirmed_via TEXT);
CREATE TABLE work_orders (wo_id INTEGER PRIMARY KEY AUTOINCREMENT, draft_id TEXT,
    session_id TEXT, asset_tag TEXT, fault_summary_en TEXT, priority TEXT, status TEXT);
"""


def build(tmp_path, drafts, work_orders):
    path = tmp_path / "inv.db"
    conn = sqlite3.connect(path)
    conn.executescript(LOOSE_SCHEMA)  # no UNIQUE(draft_id): this is the broken state to detect
    conn.executemany("INSERT INTO drafts VALUES (?, 's', 'CH-2', 'x', 'P2', ?, 1, 'voice')", drafts)
    conn.executemany(
        "INSERT INTO work_orders (draft_id, session_id, asset_tag, fault_summary_en, priority, status) "
        "VALUES (?, 's', 'CH-2', 'x', 'P2', ?)",
        work_orders,
    )
    conn.commit()
    conn.close()
    return str(path)


def test_invariants_detect_duplicate(tmp_path):
    db = build(
        tmp_path,
        drafts=[("D-1", "COMMITTED"), ("D-2", "COMMITTED")],
        work_orders=[("D-1", "OPEN"), ("D-1", "OPEN")],  # D-2 has none at all
    )
    findings = check_invariants(db)
    assert "draft D-1: 2 open work orders" in findings
    assert "draft D-2: committed without work order" in findings
    assert len(findings) == 2


def test_invariants_clean(tmp_path):
    db = build(tmp_path, drafts=[("D-1", "COMMITTED"), ("D-2", "DRAFT")], work_orders=[("D-1", "OPEN")])
    assert check_invariants(db) == []
