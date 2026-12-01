"""WsArm over a real local server, and spawn_server's per-trial database isolation."""

import asyncio

import httpx

from evals.arms.ws_arm import WsArm, spawn_server
from gva.domain import seed, store
from tests.fakes import FakeArm

SID = "wsarm-session-1"


def make_template(tmp_path, name="template.db"):
    template = tmp_path / name
    seed.build(str(template))
    return str(template)


async def collect_until(arm, kind, limit=5.0):
    async def run():
        seen = []
        async for event in arm.events():
            seen.append(event)
            if event.kind == kind:
                return seen
        return seen

    return await asyncio.wait_for(run(), timeout=limit)


async def test_ws_arm_sends_wire_frames(tmp_path):
    arms: list[FakeArm] = []

    def factory(context):
        arm = FakeArm(
            context,
            startup=[("input_transcript", {"text": "hi", "finished": True})],
            on_turn_end=[("audio", b"\x01\x00" * 8), ("turn_complete", None)],
        )
        arms.append(arm)
        return arm

    handle = await spawn_server(make_template(tmp_path), arm_factory=factory)
    voice = WsArm(handle.url, handle.origin)
    try:
        await voice.start(SID)
        await voice.mark_user_speech_start()
        await voice.send_pcm(b"\x02\x00" * 640)
        await voice.mark_user_turn_end(320)
        events = await collect_until(voice, "turn_complete")
        assert [e.kind for e in events] == ["input_transcript", "audio", "turn_complete"]
        assert events[0].data == {"text": "hi", "finished": True}
        assert events[1].data == b"\x01\x00" * 8
        assert voice.ready["sid"] == SID and voice.ready["out_rate"] == 24000

        assert arms[0].speech_starts == 1
        assert arms[0].turn_ends == [320]
        assert arms[0].pcm == [b"\x02\x00" * 640]
    finally:
        await voice.close()
        await voice.close()  # idempotent
        await handle.stop()
    assert voice.close_code == 1000

    handle = await spawn_server(make_template(tmp_path, "second.db"), arm_factory=factory)
    talker = WsArm(handle.url, handle.origin, ptt=True)
    try:
        await talker.start("wsarm-session-2")
        await talker.activity_start()
        await talker.activity_end()
        await talker.mark_user_turn_end(0)
        await collect_until(talker, "turn_complete")
        assert arms[1].activity == ["start", "end"]
    finally:
        await talker.close()
        await handle.stop()


async def test_spawn_server_isolated_databases(tmp_path):
    template = make_template(tmp_path)
    first = await spawn_server(template)
    second = await spawn_server(template)
    try:
        assert first.db_path != second.db_path != template
        conn = store.connect(first.db_path)
        draft = store.prepare_work_order(conn, "s1", "CH-2", "low pressure", "P2")
        store.confirm_draft(conn, draft["draft_id"], "voice")
        store.commit_work_order(conn, draft["draft_id"])
        conn.close()

        async with httpx.AsyncClient() as client:
            one = (await client.get(f"{first.origin}/api/work_orders")).json()
            two = (await client.get(f"{second.origin}/api/work_orders")).json()
        assert [row["wo_number"] for row in one] == ["WO-1001"]
        assert two == []  # a separate copy of the template

        template_conn = store.connect(template)
        assert store.snapshot(template_conn)["work_orders"] == []  # the template stays clean
        template_conn.close()
    finally:
        await first.stop()
        await second.stop()
