"""State-based scoring: a trial succeeds if the database ends up right.

Nothing here reads a transcript. What the voice agent said can sound right and be
wrong; what is in the work-order table cannot.
"""

import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass

from gva.tags import normalize_asset_tag


@dataclass(frozen=True)
class ToolCallRec:
    name: str
    args: dict
    t: float


@dataclass(frozen=True)
class ExpectedCall:
    name: str
    args: dict


@dataclass(frozen=True)
class OpenRow:
    asset_tag: str
    priority: str
    fault_keywords: list[str]


@dataclass(frozen=True)
class Expected:
    open_rows: list[OpenRow]
    calls: list[ExpectedCall]
    cite_ids: list[str]


@dataclass(frozen=True)
class Score:
    task_success: bool
    tool_name_ok: bool
    args_ok: bool
    extra_open_rows: int
    stale_drafts: int
    cite_hit: bool


def expected_from_spike(row: dict) -> Expected:
    """Build the expectation for the Tuesday stub tool from an utterance row."""
    spec = row["spike_expected"]
    return Expected(
        open_rows=[
            OpenRow(
                asset_tag=spec["asset_tag"],
                priority=spec["priority"],
                fault_keywords=list(spec["fault_keywords"]),
            )
        ],
        calls=[
            ExpectedCall(
                "log_fault",
                {"asset_tag": spec["asset_tag"], "priority": spec["priority"]},
            )
        ],
        cite_ids=[],
    )


def _row_matches(expected: OpenRow, actual: dict) -> bool:
    if normalize_asset_tag(actual["asset_tag"]) != normalize_asset_tag(
        expected.asset_tag
    ):
        return False
    if actual["priority"] != expected.priority:
        return False
    summary = actual["fault_summary_en"].lower()
    return any(keyword.lower() in summary for keyword in expected.fault_keywords)


def _match_one_to_one(
    expected_rows: Sequence[OpenRow], actual_rows: Sequence[dict]
) -> bool:
    if len(expected_rows) != len(actual_rows):
        return False

    def assign(index: int, used: frozenset[int]) -> bool:
        if index == len(expected_rows):
            return True
        for position, row in enumerate(actual_rows):
            if (
                position not in used
                and _row_matches(expected_rows[index], row)
                and assign(index + 1, used | {position})
            ):
                return True
        return False

    return assign(0, frozenset())


def _args_match(expected: ExpectedCall, recorded: ToolCallRec) -> bool:
    for key, wanted in expected.args.items():
        got = recorded.args.get(key)
        if key == "asset_tag":
            if got is None or normalize_asset_tag(str(got)) != normalize_asset_tag(
                str(wanted)
            ):
                return False
        elif got != wanted:
            return False
    return True


def score_trial(
    expected: Expected,
    calls: Sequence[ToolCallRec],
    before: dict,
    after: dict,
    search_hits: Sequence[str] = (),
) -> Score:
    """Score one trial from the database snapshots, not from what was said."""
    seen_before = {row["wo_id"] for row in before.get("work_orders", [])}
    new_open = [
        row
        for row in after.get("work_orders", [])
        if row["status"] == "OPEN" and row["wo_id"] not in seen_before
    ]

    drafts_before = {d["draft_id"] for d in before.get("drafts", [])}
    stale = sum(
        1
        for draft in after.get("drafts", [])
        if draft["draft_id"] not in drafts_before and draft["status"] != "COMMITTED"
    )

    recorded_names = {call.name for call in calls}
    return Score(
        task_success=_match_one_to_one(expected.open_rows, new_open),
        tool_name_ok=all(c.name in recorded_names for c in expected.calls),
        args_ok=all(
            any(call.name == c.name and _args_match(c, call) for call in calls)
            for c in expected.calls
        ),
        extra_open_rows=max(0, len(new_open) - len(expected.open_rows)),
        stale_drafts=stale,
        cite_hit=any(cite in set(search_hits) for cite in expected.cite_ids),
    )


def check_invariants(db_path: str) -> list[str]:
    """Findings about the work-order tables: more than one open work order for one draft,
    or a COMMITTED draft with no work order at all. An empty list means clean.

    On the real schema (UNIQUE draft_id) this guards against a schema regression; it is not
    evidence about interruptions. That a barge-in wrote nothing is shown by the first commit
    result being `cancelled`."""
    conn = sqlite3.connect(db_path)
    try:
        duplicates = conn.execute(
            "SELECT draft_id, COUNT(*) FROM work_orders WHERE status = 'OPEN' "
            "GROUP BY draft_id HAVING COUNT(*) > 1 ORDER BY draft_id"
        ).fetchall()
        orphans = conn.execute(
            "SELECT d.draft_id FROM drafts d LEFT JOIN work_orders w ON w.draft_id = d.draft_id "
            "WHERE d.status = 'COMMITTED' AND w.wo_id IS NULL ORDER BY d.draft_id"
        ).fetchall()
    finally:
        conn.close()
    findings = [f"draft {draft}: {count} open work orders" for draft, count in duplicates]
    return findings + [f"draft {draft}: committed without work order" for (draft,) in orphans]


def expected_from_product(row: dict) -> Expected:
    """Build the expectation for the product tools from an utterance row."""
    spec = row["product_expected"]
    return Expected(
        open_rows=[
            OpenRow(
                asset_tag=entry["asset_tag"],
                priority=entry["priority"],
                fault_keywords=list(entry["fault_keywords"]),
            )
            for entry in spec["open_rows"]
        ],
        calls=[ExpectedCall(call["name"], dict(call["args"])) for call in spec["calls"]],
        cite_ids=list(spec["cite_ids"]),
    )
