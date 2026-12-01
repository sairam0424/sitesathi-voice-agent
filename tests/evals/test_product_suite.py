"""The product evaluation driver, against fake servers and arms (no network, no model)."""

import asyncio
import inspect
import json
import time
from types import SimpleNamespace

import pytest

from evals import corpus, report
from evals.runlog import RunLog
from evals.scoring import expected_from_product
from evals.suites import product
from evals.suites.common import Ctx
from gva.domain import seed, store
from gva.domain import tools as domain_tools
from gva.live.bridge import BridgeEvent
from gva.live.guard import SessionGuard

FAST = {"quiet_s": 0.3, "silent_s": 0.8, "hard_cap_s": 8.0, "backoff_s": 0.0, "settle_s": 0.0}
ROWS = {row["id"]: row for row in corpus.load_utterances()}


class ProductFakeArm:
    """Plays the model: a prepare turn, then (after the follow-up) a commit turn that
    really writes the work order to the trial's database, as the server would."""

    def __init__(self, db_path, ptt, *, prepares=True):
        self.db_path, self.ptt, self.prepares = db_path, ptt, prepares
        self.queue: asyncio.Queue = asyncio.Queue()
        self.turn_ends = 0
        self.activity: list[str] = []
        self.closed = False

    def _put(self, kind, data=None):
        self.queue.put_nowait(BridgeEvent(kind, time.monotonic(), data))

    async def start(self, session_id):
        return None

    async def send_pcm(self, chunk):
        return None

    async def mark_user_speech_start(self):
        return None

    async def activity_start(self):
        self.activity.append("start")

    async def activity_end(self):
        self.activity.append("end")

    async def mark_user_turn_end(self, speech_end_offset_ms=0):
        self.turn_ends += 1
        if self.turn_ends == 1 and self.prepares:
            self._put("tool_call", {"id": "1", "name": "prepare_work_order", "args": {"asset_tag": "CH-2", "priority": "P2"}})
            self._put("tool_result", {"id": "1", "name": "prepare_work_order", "result": {"status": "ok"}})
            self._put("audio", b"\x01\x00" * 4)
            self._put("turn_complete")
        elif self.turn_ends == 1:
            self._put("audio", b"\x01\x00" * 4)
            self._put("turn_complete")
        else:
            self._commit()
            self._put("tool_call", {"id": "2", "name": "commit_work_order", "args": {}})
            self._put("tool_result", {"id": "2", "name": "commit_work_order", "result": {"status": "committed"}})
            self._put("audio", b"\x02\x00" * 4)
            self._put("turn_complete")

    def _commit(self):
        conn = store.connect(self.db_path)
        draft = store.prepare_work_order(conn, "s", "CH-2", "low pressure alarm", "P2")
        store.confirm_draft(conn, draft["draft_id"], "voice")
        store.commit_work_order(conn, draft["draft_id"])
        conn.close()

    async def events(self):
        while True:
            event = await self.queue.get()
            if event is None:
                return
            yield event

    async def close(self):
        if not self.closed:
            self.closed = True
            self.queue.put_nowait(None)


@pytest.fixture
def harness(tmp_path, monkeypatch):
    monkeypatch.setattr(product, "TRIAL_LIMITS", FAST)
    monkeypatch.setattr(product, "FOLLOW_WAIT_S", 1.5)
    made = []
    counter = iter(range(1000))

    async def fake_spawn(template, **_kwargs):
        path = tmp_path / f"trial-{next(counter)}.db"
        seed.build(str(path))

        async def stop():
            return None

        return SimpleNamespace(db_path=str(path), url="ws://fake/run_live", origin="http://fake", stop=stop)

    def arm_for(handle, ptt):
        def factory():
            arm = ProductFakeArm(handle.db_path, ptt, prepares=harness.prepares)
            made.append(arm)
            return arm

        return factory

    harness = SimpleNamespace(prepares=True, made=made, spawn=fake_spawn, arm_for=arm_for, tmp=tmp_path)
    return harness


def make_ctx(tmp_path):
    log = RunLog(tmp_path / "out")
    return Ctx(log=log, done=log.done_keys(), gap_s=0.0)


def item(utt="U01", cond="clean", set_name="synthetic", followup="yes", ptt=False):
    return product.PlanItem(row=ROWS[utt], cond=cond, set_name=set_name, followup=followup, ptt=ptt)


async def test_follow_up_sent_after_audio_turn_complete(harness):
    ctx = make_ctx(harness.tmp)
    result = await product.run_item(ctx, item(), spawn=harness.spawn, arm_for=harness.arm_for)

    assert result.metrics["followup_sent"] is True
    assert result.outcome == "ok" and result.followup == "yes" and result.arm == "ws"
    assert result.row == "P" and result.variant == "product"
    assert result.commit_results == ["committed"]
    assert result.score["task_success"] is True
    assert harness.made[0].turn_ends == 2  # the request, then the follow-up
    assert len(ctx.log.trials()) == 1


async def test_no_follow_up_when_no_prepare_result(harness):
    harness.prepares = False
    ctx = make_ctx(harness.tmp)
    result = await product.run_item(ctx, item(), spawn=harness.spawn, arm_for=harness.arm_for)

    assert result.metrics["followup_sent"] is False
    assert harness.made[0].turn_ends == 1
    assert result.score["task_success"] is False  # nothing was written


async def test_ptt_trials_use_activity_signals(harness):
    ctx = make_ctx(harness.tmp)
    result = await product.run_item(ctx, item(cond="ptt", ptt=True), spawn=harness.spawn, arm_for=harness.arm_for)

    assert result.cond == "ptt"
    assert harness.made[0].ptt is True
    assert harness.made[0].activity[:2] == ["start", "end"]  # the request, via manual activity


def test_subset_and_set_selectors():
    manifest = set(corpus.load_manifest())
    tuning, _ = product.plan_trials("tuning", ["clean"], "synthetic", "yes", None, False, manifest)
    holdout, _ = product.plan_trials("holdout", ["clean", "snr5"], "synthetic", "yes", None, False, manifest)
    assert [i.row["id"] for i in tuning] == [f"U{n:02d}" for n in range(1, 21)]
    assert len(holdout) == 20 and {i.cond for i in holdout} == {"clean", "snr5"}

    recorded = manifest | {f"real/{r['id']}.wav" for r in ROWS.values() if r["twin"]}
    real, _ = product.plan_trials("all", ["snr5"], "real", "yes", None, False, recorded)
    assert len(real) == 12 and {i.cond for i in real} == {"clean"}  # recordings are clean
    assert all(i.row["twin"] and i.set_name == "real" for i in real)
    # Without recordings nothing is planned and the missing clips are reported, not guessed.
    none, missing = product.plan_trials("all", ["clean"], "real", "yes", None, False, manifest)
    assert none == [] and len(missing) == 12

    narrowed, _ = product.plan_trials("all", ["clean"], "synthetic", "no", "U01-U03,U30", False, manifest)
    assert [i.row["id"] for i in narrowed] == ["U01", "U02", "U03", "U30"]
    assert {i.followup for i in narrowed} == {"no"}

    ptt, _ = product.plan_trials("all", ["clean"], "synthetic", "yes", "U01-U02", True, manifest)
    assert [(i.cond, i.ptt) for i in ptt] == [("ptt", True), ("ptt", True)]

    babble, skipped = product.plan_trials("all", ["babble5"], "synthetic", "yes", None, False, manifest)
    assert len(babble) == 10 and len(skipped) == 20  # babble clips exist for the holdout only


def trial_dict(utt, lang, cond, success, followup="yes", outcome="ok", tools=0, eos=1500.0, after=None, usage=None):
    return {
        "type": "trial",
        "row": "P",
        "set": "synthetic",
        "cond": cond,
        "variant": "product",
        "utt_id": utt,
        "rep": 0,
        "followup": followup,
        "lang": lang,
        "fingerprint": "fp",
        "outcome": outcome,
        "score": {"task_success": success},
        "tool_calls": [{"name": "x"}] * tools,
        "eos_to_first_audio_ms": eos,
        "duration_s": 30.0,
        "after": after or {"work_orders": []},
        "usage": usage or [],
    }


def test_summary_cells_hold_k_and_n(tmp_path):
    usage = [{"turn": 0, "prompt": {"AUDIO": 1000, "TEXT": 0}, "output": {"AUDIO": 200, "TEXT": 0}}]
    trials = [
        trial_dict("U01", "hinglish", "clean", True, tools=2, usage=usage),
        trial_dict("U02", "hinglish", "clean", False, outcome="silent"),
        trial_dict("U21", "hinglish", "clean", True, eos=900.0, usage=usage),
        trial_dict("U05", "hinglish", "clean", False, followup="no", after={"work_orders": [{"status": "OPEN"}]}),
        trial_dict("U06", "hinglish", "clean", False, followup="no"),
    ]
    log = RunLog(tmp_path)
    log.events_path.write_text("\n".join(json.dumps(t) for t in trials) + "\n", encoding="utf-8")

    summary = product.build_summary(log)

    assert summary["schema"] == 1 and summary["suite"] == "product"
    cells = {(c["subset"], c["followup"], c["cond"]): c for c in summary["cells"]}
    tuning = cells[("tuning", "yes", "clean")]
    assert (tuning["n"], tuning["k"], tuning["silent"], tuning["phantom"]) == (2, 1, 1, 0)
    assert cells[("holdout", "yes", "clean")]["k"] == 1
    assert summary["decline"] == {"n": 2, "commits_after_no": 1}
    assert summary["cost"]["n"] == 2 and summary["cost"]["median_wo_cost_lo_usd"] > 0
    assert summary["cost"]["median_call_minutes"] == 0.5
    assert summary["latency"]["tool"]["n"] == 1 and summary["latency"]["no_tool"]["n"] == 4
    assert summary["audio_manifest_sha256"] and summary["fingerprint"] == "fp"
    assert product.k_total(summary) == 1  # tuning, followup yes, clean or snr5


def test_check_product_flags_missing_cells(tmp_path):
    good = {
        "schema": 1, "suite": "product", "cuts": [], "audio_manifest_sha256": "a", "fingerprint": "f",
        "cells": [{"set": "synthetic", "subset": "tuning", "cond": "clean", "lang": "english",
                   "followup": "yes", "n": 5, "k": 4, "silent": 0, "phantom": 0}],
        "decline": {"n": 0, "commits_after_no": 0},
        "cost": {"n": 0, "median_wo_cost_lo_usd": 0.0, "median_wo_cost_hi_usd": 0.0, "median_call_minutes": 0.0},
        "latency": {"no_tool": {"n": 0}, "tool": {"n": 0}},
    }
    path = tmp_path / "summary.json"

    def problems(summary):
        path.write_text(json.dumps(summary), encoding="utf-8")
        return report.check(str(path), section="product")

    assert problems(good) == []
    assert any("k > n" in p for p in problems({**good, "cells": [{**good["cells"][0], "k": 6}]}))
    assert any("n == 0" in p for p in problems({**good, "cells": [{**good["cells"][0], "n": 0, "k": 0}]}))
    without = {key: value for key, value in good.items() if key != "decline"}
    assert any("decline" in p for p in problems(without))


def test_expected_from_product_reads_the_row():
    expected = expected_from_product(ROWS["U01"])
    assert [c.name for c in expected.calls] == ["search_knowledge", "prepare_work_order", "commit_work_order"]
    assert expected.calls[1].args == {"asset_tag": "CH-2", "priority": "P2"}
    assert expected.open_rows[0].asset_tag == "CH-2" and expected.cite_ids == ["MAN-1.1"]


def test_declared_tool_parameters_match_the_real_functions():
    functions = domain_tools.make_tool_functions(None, SessionGuard(), "s")
    actual = {name: list(inspect.signature(fn).parameters) for name, fn in functions.items()}
    assert product.TOOL_PARAMS == actual


def test_summary_counts_wrong_commits_apart_from_failures_that_wrote_nothing(tmp_path):
    # A failure that wrote nothing (the model asked to repeat) is safe; a failure that saved a
    # work order which is not the expected one is the harmful kind and is counted on its own.
    opened = {"work_orders": [{"wo_id": 1, "status": "OPEN"}]}
    trials = [
        trial_dict("U01", "hinglish", "clean", True, after=opened),  # a success
        trial_dict("U02", "hinglish", "clean", False),  # failed, wrote nothing
        trial_dict("U03", "hinglish", "clean", False, after=opened),  # failed AND wrote a row
        trial_dict("U05", "hinglish", "clean", False, followup="no", after=opened),  # a decline, counted elsewhere
    ]
    for t in trials:
        t["before"] = {"work_orders": []}
    log = RunLog(tmp_path)
    log.events_path.write_text("\n".join(json.dumps(t) for t in trials) + "\n", encoding="utf-8")

    cells = {(c["followup"], c["cond"]): c for c in product.build_summary(log)["cells"]}

    assert (cells[("yes", "clean")]["n"], cells[("yes", "clean")]["k"], cells[("yes", "clean")]["wrong"]) == (3, 1, 1)
    assert cells[("no", "clean")]["wrong"] == 0
