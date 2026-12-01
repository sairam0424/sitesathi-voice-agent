"""The WebSocket server: origin and session rules, relay, guard feeding, latency, usage."""

import json

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from gva import config, server
from gva.costs import UsageRec
from gva.domain import seed, store
from gva.live.runconfig import LiveSettings
from tests.fakes import FakeArm

PORT = 8765
ORIGIN = f"http://127.0.0.1:{PORT}"
ORIGINS = [ORIGIN, f"http://localhost:{PORT}"]
SID = "session-0001"


class Harness:
    """A TestClient over create_app with a fake arm per connection."""

    def __init__(self, tmp_path, **arm_kwargs):
        self.db = str(tmp_path / "t.db")
        seed.build(self.db)
        self.log_dir = str(tmp_path / "logs")
        self.arms: list[FakeArm] = []
        self.arm_kwargs = arm_kwargs

    def factory(self, context):
        arm = FakeArm(context, **self.arm_kwargs)
        self.arms.append(arm)
        return arm

    def client(self, **app_kwargs):
        app = server.create_app(
            LiveSettings(),
            self.db,
            "be brief",
            log_dir=self.log_dir,
            arm_factory=self.factory,
            allowed_origins=app_kwargs.pop("allowed_origins", ORIGINS),
            **app_kwargs,
        )
        return TestClient(app)


def connect(client, sid=SID, origin=ORIGIN, extra=""):
    headers = {"origin": origin} if origin else {}
    return client.websocket_connect(f"/run_live?sid={sid}{extra}", headers=headers)


def close_code(client, **kwargs):
    """Connect and return the close code the server sends instead of a session."""
    with connect(client, **kwargs) as ws:
        with pytest.raises(WebSocketDisconnect) as info:
            ws.receive_json()
        return info.value.code


def send_control(ws, action, **fields):
    ws.send_text(json.dumps({"type": "control", "action": action, **fields}))


def read_until(ws, frame_type):
    """Read JSON frames until one of this type arrives; return it."""
    while True:
        message = ws.receive()
        if message.get("text") is not None:
            frame = json.loads(message["text"])
            if frame["type"] == frame_type:
                return frame


def test_foreign_origin_closed_1008(tmp_path):
    client = Harness(tmp_path).client()
    assert close_code(client, origin="http://evil.example") == 1008
    assert close_code(client, origin=f"http://127.0.0.1:{PORT + 1}") == 1008


def test_missing_origin_closed_1008(tmp_path):
    assert close_code(Harness(tmp_path).client(), origin=None) == 1008


def test_invalid_sid_closed_1008(tmp_path):
    client = Harness(tmp_path).client()
    assert close_code(client, sid="short") == 1008
    assert close_code(client, sid="bad%20sid%20with%20spaces") == 1008
    assert close_code(client, sid="x" * 65) == 1008


def test_duplicate_active_sid_closed_1008(tmp_path):
    client = Harness(tmp_path).client()
    with connect(client) as first:
        assert first.receive_json()["type"] == "ready"
        assert close_code(client) == 1008  # the same sid while the first is open


def test_sid_reusable_after_close(tmp_path):
    client = Harness(tmp_path).client()
    with connect(client) as ws:
        assert ws.receive_json()["type"] == "ready"
        send_control(ws, "end")
    with connect(client) as again:
        assert again.receive_json()["type"] == "ready"


def test_ready_frame_fields(tmp_path):
    with connect(Harness(tmp_path).client()) as ws:
        ready = ws.receive_json()
    assert ready == {
        "type": "ready",
        "sid": SID,
        "model": config.LIVE_MODEL,
        "in_rate": 16000,
        "out_rate": 24000,
    }


def test_binary_frames_reach_arm(tmp_path):
    harness = Harness(tmp_path)
    with connect(harness.client()) as ws:
        ws.receive_json()
        ws.send_bytes(b"\x01\x00" * 640)
        ws.send_bytes(b"\x02\x00" * 100)  # any even length is accepted
        send_control(ws, "end")
    assert harness.arms[0].pcm == [b"\x01\x00" * 640, b"\x02\x00" * 100]


def test_interrupted_forwarded_and_guard_notified(tmp_path):
    harness = Harness(tmp_path, startup=[("interrupted", None)])
    with connect(harness.client()) as ws:
        ws.receive_json()
        assert ws.receive_json() == {"type": "interrupted"}
        send_control(ws, "end")
    assert harness.arms[0].context.guard.epoch == 1


def test_audio_bytes_forwarded_as_binary(tmp_path):
    harness = Harness(tmp_path, startup=[("audio", b"\x07\x00" * 480)])
    with connect(harness.client()) as ws:
        ws.receive_json()
        assert ws.receive_bytes() == b"\x07\x00" * 480


def test_queue_closed_on_client_disconnect(tmp_path):
    harness = Harness(tmp_path)
    with connect(harness.client()) as ws:
        ws.receive_json()
    assert harness.arms[0].closed is True  # closing the socket alone ends the session


def test_bad_frame_reports_error_and_continues(tmp_path):
    harness = Harness(tmp_path)
    with connect(harness.client()) as ws:
        ws.receive_json()
        ws.send_text("this is not json")
        assert ws.receive_json()["code"] == "bad_frame"
        ws.send_bytes(b"\x01")  # an odd length cannot be 16-bit samples
        assert ws.receive_json()["code"] == "bad_frame"
        send_control(ws, "dance")
        assert ws.receive_json()["code"] == "bad_frame"
        ws.send_text(json.dumps({"type": "hello"}))
        assert ws.receive_json()["code"] == "bad_frame"
        ws.send_bytes(b"\x01\x00" * 640)  # the session carries on
        send_control(ws, "end")
    assert harness.arms[0].pcm == [b"\x01\x00" * 640]


def test_mute_outside_push_to_talk_is_bad_frame(tmp_path):
    harness = Harness(tmp_path)
    with connect(harness.client()) as ws:
        ws.receive_json()
        send_control(ws, "mute")
        assert ws.receive_json()["code"] == "bad_frame"
        send_control(ws, "unmute")
        assert ws.receive_json()["code"] == "bad_frame"
    assert harness.arms[0].activity == []


def test_ready_tool_and_transcript_frames_forwarded(tmp_path):
    call = {"id": "c1", "name": "search_knowledge", "args": {"query_en": "leak"}}
    result = {"id": "c1", "name": "search_knowledge", "result": {"status": "ok", "hits": []}}
    harness = Harness(
        tmp_path,
        startup=[
            ("input_transcript", {"text": "CH-2", "finished": False}),
            ("tool_call", call),
            ("tool_result", result),
            ("output_transcript", {"text": "Okay", "finished": True}),
            ("turn_complete", None),
        ],
    )
    with connect(harness.client()) as ws:
        assert ws.receive_json()["type"] == "ready"
        frames = [ws.receive_json() for _ in range(5)]
    assert frames == [
        {"type": "input_transcript", "text": "CH-2", "finished": False},
        {"type": "tool_call", **call},
        {"type": "tool_result", **result},
        {"type": "output_transcript", "text": "Okay", "finished": True},
        {"type": "turn_complete"},
    ]


def test_admin_lists_work_orders(tmp_path):
    harness = Harness(tmp_path)
    conn = store.connect(harness.db)
    draft = store.prepare_work_order(conn, "s1", "CH-2", "low pressure", "P2")
    store.confirm_draft(conn, draft["draft_id"], "voice")
    store.commit_work_order(conn, draft["draft_id"])
    conn.close()

    client = harness.client()
    rows = client.get("/api/work_orders").json()
    assert rows == [
        {
            "wo_number": "WO-1001",
            "asset_tag": "CH-2",
            "fault_summary_en": "low pressure",
            "priority": "P2",
            "status": "OPEN",
        }
    ]
    assert client.get("/admin").status_code == 200
    assert client.get("/healthz").json() == {"ok": True}


def usage_event(turn, audio_in, audio_out):
    rec = UsageRec(
        turn=turn,
        prompt={"AUDIO": audio_in, "TEXT": 0},
        output={"AUDIO": audio_out, "TEXT": 0},
    )
    return ("usage", rec)


def test_usage_logged_per_event(tmp_path):
    # Usage A arrives mid-turn 0; B trails the turn_complete, so it replaces turn 0's record;
    # after more audio, C belongs to turn 1.
    harness = Harness(
        tmp_path,
        startup=[
            usage_event(9, 100, 40),
            ("turn_complete", None),
            usage_event(9, 110, 45),
            ("audio", b"\x01\x00"),
            usage_event(9, 60, 20),
        ],
    )
    with connect(harness.client()) as ws:
        ws.receive_json()
        first = ws.receive_json()
        assert first["type"] == "usage" and first["prompt_tokens"] == 100
        assert first["rec"] == {
            "turn": 0,
            "prompt": {"AUDIO": 100, "TEXT": 0},
            "output": {"AUDIO": 40, "TEXT": 0},
        }
        assert first["cost_lo_usd"] > 0 and first["cost_hi_usd"] >= first["cost_lo_usd"]
        read_until(ws, "turn_complete")
        trailing = read_until(ws, "usage")
        assert trailing["rec"]["turn"] == 0 and trailing["prompt_tokens"] == 110
        last = read_until(ws, "usage")
        assert last["rec"]["turn"] == 1 and last["output_tokens"] == 20
        assert last["cost_lo_usd"] > trailing["cost_lo_usd"]  # two turns now, not one
        send_control(ws, "end")

    lines = (tmp_path / "logs" / "turns.jsonl").read_text(encoding="utf-8").splitlines()
    rows = [json.loads(line) for line in lines]
    assert len(rows) == 3  # one row per usage event, replaced or not
    assert {row["sid"] for row in rows} == {SID}
    assert [row["turn"] for row in rows] == [0, 0, 1]
    assert rows[0]["prompt"] == {"AUDIO": 100, "TEXT": 0} and "t" in rows[0]


def test_user_turn_end_reaches_guard_and_starts_latency_clock(tmp_path):
    harness = Harness(
        tmp_path,
        prepare_draft="D-1",
        startup=[("audio", b"\x01\x00" * 4), ("turn_complete", None)],
        on_turn_end=[("audio", b"\x02\x00" * 4)],
    )
    with connect(harness.client()) as ws:
        ws.receive_json()
        read_until(ws, "turn_complete")  # the read-back was heard
        guard = harness.arms[0].context.guard
        assert guard.authorize_commit("D-1").reason == "awaiting_user_turn"

        send_control(ws, "user_turn_end", speech_end_offset_ms=320)
        frame = read_until(ws, "latency")
        assert frame["with_tool"] is False and frame["last_ms"] > 0
        assert guard.authorize_commit("D-1") is None
        send_control(ws, "end")
    assert harness.arms[0].turn_ends == [320]


def test_user_speech_start_counts_as_an_interruption(tmp_path):
    harness = Harness(tmp_path)
    with connect(harness.client()) as ws:
        ws.receive_json()
        send_control(ws, "user_speech_start")
        send_control(ws, "end")
    assert harness.arms[0].speech_starts == 1
    assert harness.arms[0].context.guard.epoch == 1


def test_latency_frame_groups_tool_and_no_tool_turns(tmp_path):
    call = {"id": "c1", "name": "search_knowledge", "args": {}}
    harness = Harness(
        tmp_path,
        on_turn_end=[("tool_call", call), ("audio", b"\x01\x00"), ("turn_complete", None)],
    )
    with connect(harness.client()) as ws:
        ws.receive_json()
        send_control(ws, "user_turn_end")
        first = read_until(ws, "latency")
        assert first["with_tool"] is True
        assert first["groups"]["tool"] == {
            "n": 0,
            "p50_ms": None,
            "p95_ms": None,
            "indicative": True,
        }
        read_until(ws, "turn_complete")

        harness.arms[0].on_turn_end = [("audio", b"\x01\x00"), ("turn_complete", None)]
        send_control(ws, "user_turn_end")
        second = read_until(ws, "latency")
        assert second["with_tool"] is False
        assert second["groups"]["tool"]["n"] == 1  # the first turn, filed at its turn_complete
        send_control(ws, "end")


def test_session_cap_closes_1008(tmp_path):
    client = Harness(tmp_path).client(max_sessions=1)
    with connect(client, sid="session-0001") as first:
        assert first.receive_json()["type"] == "ready"
        assert close_code(client, sid="session-0002") == 1008


def test_session_time_limit_sends_error_and_closes(tmp_path):
    client = Harness(tmp_path).client(max_session_s=1)
    with connect(client) as ws:
        ws.receive_json()
        frame = ws.receive_json()
        assert frame == {"type": "error", "code": "session_cap", "message": "session time limit"}
        with pytest.raises(WebSocketDisconnect) as info:
            ws.receive_json()
        assert info.value.code == 1000


def test_upstream_error_forwarded_as_error_frame(tmp_path):
    detail = "boom with a private detail"
    harness = Harness(tmp_path, startup=[("error", {"code": "upstream_error", "message": detail})])
    with connect(harness.client()) as ws:
        ws.receive_json()
        frame = ws.receive_json()
        assert frame["type"] == "error" and frame["code"] == "upstream_error"
        assert "private" not in frame["message"]  # the detail is logged, not sent
        with pytest.raises(WebSocketDisconnect) as info:
            ws.receive_json()
        assert info.value.code == 1011


def test_push_to_talk_param_maps_to_activity_signals(tmp_path):
    harness = Harness(tmp_path)
    with connect(harness.client(), extra="&ptt=1") as ws:
        ws.receive_json()
        send_control(ws, "unmute")
        send_control(ws, "mute")
        send_control(ws, "end")
    arm = harness.arms[0]
    assert arm.activity == ["start", "end"]
    assert arm.context.settings.push_to_talk is True


def test_a_failed_session_setup_frees_its_slot(tmp_path):
    # With a database that cannot be opened every connection fails, but each failure must give
    # its slot back: the third attempt is still a setup failure (1011), never "too many sessions".
    harness = Harness(tmp_path)
    harness.db = str(tmp_path / "no-such-directory" / "t.db")
    client = harness.client(max_sessions=1)

    for sid in ("session-0001", "session-0002", "session-0003"):
        with connect(client, sid=sid) as ws:
            frame = ws.receive_json()
            assert frame["type"] == "error" and frame["code"] == "upstream_error"
            with pytest.raises(WebSocketDisconnect) as info:
                ws.receive_json()
            assert info.value.code == 1011, sid
    assert harness.arms == []  # no arm was ever built


class BrokenArm(FakeArm):
    async def send_pcm(self, chunk):
        raise ValueError("the adapter failed with a private detail")


def test_a_crashed_relay_task_is_reported_as_an_upstream_error(tmp_path):
    # It used to end the session as a normal close with no explanation.
    harness = Harness(tmp_path)
    app = server.create_app(
        LiveSettings(), harness.db, "x", log_dir=harness.log_dir,
        arm_factory=lambda context: BrokenArm(context), allowed_origins=ORIGINS,
    )
    with connect(TestClient(app)) as ws:
        ws.receive_json()
        ws.send_bytes(b"\x00\x00")
        frame = ws.receive_json()
        assert frame["type"] == "error" and frame["code"] == "upstream_error"
        assert "private" not in frame["message"]
        with pytest.raises(WebSocketDisconnect) as info:
            ws.receive_json()
        assert info.value.code == 1011


def test_the_server_refuses_a_non_loopback_host(monkeypatch):
    # There is no authentication on the routes, so listening beyond this machine is refused.
    # uvicorn.run is replaced so that this test can never bind a port, whatever main() does.
    started = []
    monkeypatch.setattr(server.uvicorn, "run", lambda *args, **kwargs: started.append(kwargs))
    monkeypatch.setattr(server.config, "load_env", lambda: None)

    assert server.main(["--host", "0.0.0.0", "--db", "unused.db"]) == 2
    assert server.main(["--host", "192.168.1.20", "--db", "unused.db"]) == 2
    assert started == []

    assert server.main(["--host", "127.0.0.1", "--db", "unused.db"]) == 0  # loopback is allowed
    assert [k["host"] for k in started] == ["127.0.0.1"]
