"""The text sibling against the real text model: a fault report, then a yes, leaves a row."""

import pytest

from gva import text_agent
from gva.domain import seed, store

pytestmark = pytest.mark.live


async def test_text_agent_two_turn_exchange_leaves_a_work_order(tmp_path):
    db = tmp_path / "t.db"
    seed.build(str(db))
    sibling = text_agent.build_text_agent(str(db))
    try:
        first = await text_agent.run_text_turn(
            sibling,
            "CH-2 has a low pressure alarm, priority P2. Please raise a work order.",
        )
        assert first  # the agent read the draft back and asked for a yes
        await text_agent.run_text_turn(sibling, "yes")

        rows = store.snapshot(sibling.conn)["work_orders"]
        assert len(rows) == 1
        assert rows[0]["asset_tag"] == "CH-2" and rows[0]["priority"] == "P2"
    finally:
        sibling.conn.close()
