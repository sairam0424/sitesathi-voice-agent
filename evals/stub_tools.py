"""Stand-in backend tools for the Tuesday spike (no database, nothing persisted)."""

import asyncio
import uuid
from copy import deepcopy

SLOW_LOOKUP_S = 3.0
SLOW_WRITE_S = 4.0


class StubBackend:
    """An in-memory work-order list the harness can read as a snapshot."""

    def __init__(self) -> None:
        self._work_orders: list[dict] = []
        self._drafts: dict[str, dict] = {}

    async def log_fault(
        self, asset_tag: str, fault_summary_en: str, priority: str
    ) -> dict:
        """Log a fault as a work order.

        Args:
            asset_tag: The equipment tag, for example CH-2.
            fault_summary_en: A short English summary of the fault.
            priority: P1, P2 or P3.
        """
        row = self._append_row(asset_tag, fault_summary_en, priority)
        return {"status": "ok", "wo_id": row["wo_id"]}

    def _append_row(self, asset_tag: str, fault_summary_en: str, priority: str) -> dict:
        row = {
            "wo_id": len(self._work_orders) + 1,
            "asset_tag": asset_tag,
            "fault_summary_en": fault_summary_en,
            "priority": priority,
            "status": "OPEN",
        }
        self._work_orders.append(row)
        return row

    async def prepare_fault(
        self, asset_tag: str, fault_summary_en: str, priority: str
    ) -> dict:
        """Prepare a draft work order. It is not saved until commit_fault is called.

        Args:
            asset_tag: The equipment tag, for example CH-2.
            fault_summary_en: A short English summary of the fault.
            priority: P1, P2 or P3.
        """
        draft_id = "D-" + uuid.uuid4().hex[:8]
        self._drafts[draft_id] = {
            "asset_tag": asset_tag,
            "fault_summary_en": fault_summary_en,
            "priority": priority,
        }
        readback = (
            f"{asset_tag}: {fault_summary_en}, priority {priority}. Shall I save it?"
        )
        return {"status": "ok", "draft_id": draft_id, "readback": readback}

    async def commit_fault(self, draft_id: str) -> dict:
        """Save a prepared draft as a work order.

        Args:
            draft_id: The draft id returned by prepare_fault.
        """
        draft = self._drafts.get(draft_id)
        if draft is None:
            return {"status": "unknown_draft"}
        row = self._append_row(**draft)
        return {"status": "committed", "wo_id": row["wo_id"]}

    async def slow_lookup(self, query_en: str) -> dict:
        """Look up equipment documents. This is slow on purpose.

        Args:
            query_en: Keywords in English.
        """
        await asyncio.sleep(SLOW_LOOKUP_S)
        hits = [
            {
                "cite": "MAN-1.1",
                "title": "Low pressure alarm: first checks",
                "text": "Check the gauge.",
            }
        ]
        return {"status": "ok", "hits": hits}

    async def slow_write(
        self, asset_tag: str, fault_summary_en: str, priority: str
    ) -> dict:
        """Write a work order directly. This is slow on purpose.

        Args:
            asset_tag: The equipment tag, for example CH-2.
            fault_summary_en: A short English summary of the fault.
            priority: P1, P2 or P3.
        """
        await asyncio.sleep(SLOW_WRITE_S)
        self._append_row(asset_tag, fault_summary_en, priority)
        return {"status": "ok"}

    def snapshot(self) -> dict:
        return {"work_orders": deepcopy(self._work_orders)}

    def tools(self) -> dict:
        return {"log_fault": self.log_fault}

    def all_tools(self) -> dict:
        return {
            "log_fault": self.log_fault,
            "prepare_fault": self.prepare_fault,
            "commit_fault": self.commit_fault,
            "slow_lookup": self.slow_lookup,
            "slow_write": self.slow_write,
        }
