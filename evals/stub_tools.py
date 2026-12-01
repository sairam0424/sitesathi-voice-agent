"""Stand-in backend tools for the Tuesday spike (no database, nothing persisted)."""

from copy import deepcopy


class StubBackend:
    """An in-memory work-order list the harness can read as a snapshot."""

    def __init__(self) -> None:
        self._work_orders: list[dict] = []

    async def log_fault(
        self, asset_tag: str, fault_summary_en: str, priority: str
    ) -> dict:
        """Log a fault as a work order.

        Args:
            asset_tag: The equipment tag, for example CH-2.
            fault_summary_en: A short English summary of the fault.
            priority: P1, P2 or P3.
        """
        row = {
            "wo_id": len(self._work_orders) + 1,
            "asset_tag": asset_tag,
            "fault_summary_en": fault_summary_en,
            "priority": priority,
            "status": "OPEN",
        }
        self._work_orders.append(row)
        return {"status": "ok", "wo_id": row["wo_id"]}

    def snapshot(self) -> dict:
        return {"work_orders": deepcopy(self._work_orders)}

    def tools(self) -> dict:
        return {"log_fault": self.log_fault}
