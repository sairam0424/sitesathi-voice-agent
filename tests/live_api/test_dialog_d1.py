"""Dialog D1 against the real model: a Hinglish fault report, a read-back, a spoken yes.

The clip goes through WsArm to a real local server (spawn_server) that talks to the live
model. Success is read from that trial's own database, not from what was said.
"""

import pytest

from evals import corpus
from evals.runlog import RunLog
from evals.suites import product
from evals.suites.common import Ctx

pytestmark = pytest.mark.live


async def test_dialog_d1_creates_work_order_wo_1001(tmp_path):
    product.ensure_template()
    rows = {row["id"]: row for row in corpus.load_utterances()}
    log = RunLog(tmp_path)
    ctx = Ctx(log=log, done=set(), gap_s=0.0)
    item = product.PlanItem(
        row=rows["U01"], cond="clean", set_name="synthetic", followup="yes", ptt=False
    )

    result = await product.run_item(ctx, item)

    assert result.outcome == "ok", result.outcome
    assert (
        result.metrics["followup_sent"] is True
    )  # the read-back was heard, then the yes
    assert result.commit_results == ["committed"]
    work_orders = result.after["work_orders"]
    assert len(work_orders) == 1
    assert work_orders[0]["wo_id"] == 1  # shown as WO-1001
    assert work_orders[0]["asset_tag"] == "CH-2"
