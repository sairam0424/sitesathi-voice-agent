"""The synthetic CMMS store: drafts, work orders, knowledge search and idempotent commit."""

import sqlite3
import threading

import pytest

from gva.domain import seed, store


@pytest.fixture
def conn(tmp_path):
    path = tmp_path / "t.db"
    seed.build(str(path))
    connection = store.connect(str(path))
    yield connection
    connection.close()


def prepared(conn, session="s1", tag="CH-2", fault="low pressure alarm", priority="P2"):
    return store.prepare_work_order(conn, session, tag, fault, priority)


def test_prepare_correction_updates_draft_in_place(conn):
    first = prepared(conn)
    assert first["status"] == "ok" and first["draft_id"].startswith("D-")
    assert first["readback"] == "CH-2: low pressure alarm, priority P2. Shall I save it?"
    store.confirm_draft(conn, first["draft_id"], "voice")

    second = prepared(conn, tag="ch 2", fault="high temperature", priority="P1")

    assert second["status"] == "ok" and second["draft_id"] == first["draft_id"]
    row = store.snapshot(conn)["drafts"][0]
    assert row["fault_summary_en"] == "high temperature" and row["priority"] == "P1"
    assert row["confirmed"] == 0  # a correction clears the earlier yes
    assert len(store.snapshot(conn)["drafts"]) == 1


def test_prepare_after_commit_returns_duplicate(conn):
    draft = prepared(conn)
    store.confirm_draft(conn, draft["draft_id"], "voice")
    committed = store.commit_work_order(conn, draft["draft_id"])

    again = prepared(conn, fault="another fault")

    assert again["status"] == "duplicate"
    assert again["duplicate_of"] == committed["wo_number"]
    assert prepared(conn, session="s2")["status"] == "ok"  # another session is separate


def test_commit_twice_yields_one_open_row(conn):
    draft = prepared(conn)
    store.confirm_draft(conn, draft["draft_id"], "voice")

    first = store.commit_work_order(conn, draft["draft_id"])
    second = store.commit_work_order(conn, draft["draft_id"])

    assert first["status"] == "committed" and first["wo_number"] == "WO-1001"
    assert second["status"] == "already_committed"
    assert second["wo_number"] == first["wo_number"]
    open_rows = [r for r in store.snapshot(conn)["work_orders"] if r["status"] == "OPEN"]
    assert len(open_rows) == 1
    assert store.list_work_orders(conn)[0]["wo_number"] == "WO-1001"


def test_commit_unknown_draft_refused(conn):
    result = store.commit_work_order(conn, "D-deadbeef")
    assert result["status"] == "unknown_draft"
    assert store.snapshot(conn)["work_orders"] == []
    assert store.confirm_draft(conn, "D-deadbeef", "voice")["status"] == "unknown_draft"


def test_commit_refused_when_unconfirmed(conn):
    draft = prepared(conn)
    result = store.commit_work_order(conn, draft["draft_id"])
    assert result["status"] == "refused"
    assert store.snapshot(conn)["work_orders"] == []


def test_unknown_asset_returns_retryable_error(conn):
    unknown = prepared(conn, tag="ZZ-9")
    assert unknown["status"] == "unknown_asset" and unknown["retryable"] is True
    bad = prepared(conn, priority="P7")
    assert bad["status"] == "invalid_priority" and bad["retryable"] is True
    assert store.snapshot(conn)["drafts"] == []


def test_search_returns_cite_ids(conn):
    result = store.search_knowledge(conn, "low pressure alarm on the chiller", "CH-2")
    assert result["status"] == "ok"
    assert result["hits"][0]["cite"] == "MAN-1.1"
    assert set(result["hits"][0]) == {"cite", "title", "text"}
    assert len(result["hits"]) <= 3
    # An asset of another family still reaches the general document for its fault type.
    other = store.search_knowledge(conn, "vibration bearing", "AHU-3")
    assert "MAN-1.3" in [h["cite"] for h in other["hits"]]


def test_search_no_hits_returns_status(conn):
    assert store.search_knowledge(conn, "zzzzqqq xxyyzz")["status"] == "no_hits"
    assert store.search_knowledge(conn, "!!! ???")["status"] == "no_hits"
    assert store.search_knowledge(conn, "")["hits"] == []


def test_corpus_docs_all_marked_synthetic(conn):
    docs = sorted(seed.CORPUS_DIR.glob("*.md"))
    assert len(docs) == 12
    for doc in docs:
        head = doc.read_text(encoding="utf-8").split("---")[1]
        assert "synthetic: true" in head, doc.name
    count = conn.execute("SELECT COUNT(*) FROM kb_docs").fetchone()[0]
    assert count == 12


def test_store_usable_from_other_thread(conn):
    outcome = {}

    def work():
        outcome["result"] = store.search_knowledge(conn, "leak seal", "PMP-2")

    thread = threading.Thread(target=work)
    thread.start()
    thread.join(timeout=5)
    assert outcome["result"]["status"] == "ok"


def test_work_orders_draft_id_is_unique_at_db_level(conn):
    insert = (
        "INSERT INTO work_orders (draft_id, session_id, asset_tag, fault_summary_en,"
        " priority, status) VALUES ('D-1', 's', 'CH-1', 'x', 'P3', 'OPEN')"
    )
    conn.execute(insert)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(insert)
