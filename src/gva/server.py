"""The local WebSocket server between the browser (or the evaluation harness) and the model.

    uv run python -m gva.server --host 127.0.0.1 --port 8765 --db data/demo.db

One SessionContext (guard, tools, agent) is built per connection. Two relay tasks run
under asyncio.wait: browser to model, and model to browser. Whichever ends first ends the
session; the other is cancelled and everything is closed in a finally.
"""

import argparse
import asyncio
import json
import logging
import re
import sqlite3
import sys
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import uvicorn
from fastapi import FastAPI, WebSocket
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.websockets import WebSocketDisconnect

from gva import config
from gva.costs import UsageRec, session_cost_bounds
from gva.domain import store
from gva.latency import LatencyTracker
from gva.live.bridge import UPSTREAM_ERRORS, AdkArm, BridgeEvent, LiveArm
from gva.live.runconfig import PRODUCT_SETTINGS, LiveSettings
from gva.session import SessionContext, build_session_context, product_instruction

LOGGER = logging.getLogger(__name__)
SID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
WEB_DIR = Path(__file__).resolve().parents[2] / "web"
GUARD_EVENTS = ("audio", "interrupted", "turn_complete")
SEND_ERRORS = (WebSocketDisconnect, RuntimeError)  # a send after the client has gone
COST_ERRORS = (ValueError, KeyError, TypeError)
SESSION_ERRORS = (*UPSTREAM_ERRORS, sqlite3.Error, OSError)  # a failure to build or run a session
UPSTREAM_MESSAGE = "upstream error"
LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")


class Session:
    """The state and the two relay loops of one WebSocket connection."""

    def __init__(
        self,
        ws: WebSocket,
        context: SessionContext,
        arm: LiveArm,
        log_path: Path,
        max_session_s: float,
    ) -> None:
        self.ws, self.context, self.arm = ws, context, arm
        self.log_path, self.max_session_s = log_path, max_session_s
        self.latency = LatencyTracker()
        self.usage_by_turn: dict[int, UsageRec] = {}
        self.completed_turns = 0
        self.last_kind: str | None = None

    async def send_error(self, code: str, message: str) -> None:
        await self.ws.send_json({"type": "error", "code": code, "message": message})

    async def run(self) -> int:
        """Relay until one side ends or the time limit passes; return the close code."""
        browser = asyncio.create_task(self._browser_to_model())
        model = asyncio.create_task(self._model_to_browser())
        try:
            done, pending = await asyncio.wait(
                {browser, model},
                timeout=self.max_session_s,
                return_when=asyncio.FIRST_COMPLETED,
            )
        except asyncio.CancelledError:  # the handler itself was cancelled: do not leave the relays
            browser.cancel()
            model.cancel()
            raise
        code = 1000
        if not done:
            await self._try_send_error("session_cap", "session time limit")
        elif model in done and not model.cancelled() and model.exception() is None:
            code = 1011 if model.result() == "upstream_error" else 1000
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.wait(
                pending
            )  # unlike gather, never re-raises a child's cancellation
        crashed = [
            task.exception()
            for task in done | pending
            if not task.cancelled()
            and task.exception() is not None
            and not isinstance(task.exception(), WebSocketDisconnect)
        ]
        for exc in crashed:
            LOGGER.error("relay task ended with %r", exc)
        if crashed and done:  # a relay crashed (not the time limit): say so instead of a quiet close
            await self._try_send_error("upstream_error", UPSTREAM_MESSAGE)
            code = 1011
        return code

    async def _try_send_error(self, code: str, message: str) -> None:
        try:
            await self.send_error(code, message)
        except SEND_ERRORS:
            LOGGER.info("client gone before the %s frame", code)

    async def _browser_to_model(self) -> None:
        while True:
            message = await self.ws.receive()
            if message["type"] == "websocket.disconnect":
                return
            data = message.get("bytes")
            if data is not None:
                if len(data) % 2:
                    await self.send_error(
                        "bad_frame", "audio frames must hold 16-bit samples"
                    )
                else:
                    await self.arm.send_pcm(data)
            elif message.get("text") is not None and await self._handle_text(
                message["text"]
            ):
                return

    async def _handle_text(self, text: str) -> bool:
        """Handle one control frame. Returns True when the client asked to end."""
        try:
            frame = json.loads(text)
        except json.JSONDecodeError:
            frame = None
        if not isinstance(frame, dict) or frame.get("type") != "control":
            await self.send_error("bad_frame", "expected a control frame")
            return False
        action = frame.get("action")
        if action == "end":
            return True
        if action == "user_speech_start":
            self.context.guard.on_event("user_speech_start")
            await self.arm.mark_user_speech_start()
        elif action == "user_turn_end":
            await self._user_turn_end(frame)
        elif action in ("mute", "unmute") and self.context.settings.push_to_talk:
            await (
                self.arm.activity_end()
                if action == "mute"
                else self.arm.activity_start()
            )
        else:
            await self.send_error(
                "bad_frame", f"unknown or unavailable action {action!r}"
            )
        return False

    async def _user_turn_end(self, frame: dict) -> None:
        offset = frame.get("speech_end_offset_ms", 0)
        if (
            isinstance(offset, bool)
            or not isinstance(offset, (int, float))
            or offset < 0
        ):
            await self.send_error(
                "bad_frame", "speech_end_offset_ms must be a number of 0 or more"
            )
            return
        self.context.guard.on_event("user_turn_end")
        self.latency.on_user_turn_end(time.monotonic(), offset)
        await self.arm.mark_user_turn_end(int(offset))

    async def _model_to_browser(self) -> str:
        async for event in self.arm.events():
            outcome = await self._relay(event)
            if outcome:
                return outcome
        return "ended"

    async def _relay(self, event: BridgeEvent) -> str | None:
        kind = event.kind
        if kind in GUARD_EVENTS:
            self.context.guard.on_event(kind)
        if kind == "audio":
            await self.ws.send_bytes(event.data)
            frame = self.latency.on_audio(event.t)
            if frame:
                await self.ws.send_json(frame)
        elif kind in ("input_transcript", "output_transcript", "tool_result"):
            await self.ws.send_json({"type": kind, **event.data})
        elif kind == "tool_call":
            self.latency.on_tool_call()
            await self.ws.send_json({"type": kind, **event.data})
        elif kind in ("interrupted", "turn_complete"):
            await self.ws.send_json({"type": kind})
            if kind == "turn_complete":
                self.latency.on_turn_complete()
                self.completed_turns += 1
        elif kind == "usage":
            await self._relay_usage(event.data)
            return None
        elif kind == "error":
            LOGGER.error(
                "upstream error on %s: %s", self.context.session_id, event.data
            )
            await self.send_error("upstream_error", UPSTREAM_MESSAGE)
            return "upstream_error"
        self.last_kind = kind
        return None

    async def _relay_usage(self, rec: UsageRec) -> None:
        trailing = self.last_kind == "turn_complete" and self.completed_turns > 0
        turn = self.completed_turns - 1 if trailing else self.completed_turns
        numbered = replace(rec, turn=turn)
        self.usage_by_turn[turn] = numbered
        self._append_usage_log(numbered)

        frame = {
            "type": "usage",
            "prompt_tokens": sum(numbered.prompt.values()),
            "output_tokens": sum(numbered.output.values()),
            "rec": {
                "turn": turn,
                "prompt": dict(numbered.prompt),
                "output": dict(numbered.output),
            },
        }
        try:
            records = [self.usage_by_turn[k] for k in sorted(self.usage_by_turn)]
            bounds = session_cost_bounds(records)
            frame.update(cost_lo_usd=bounds.lo_usd, cost_hi_usd=bounds.hi_usd)
        except COST_ERRORS:
            LOGGER.exception("cost conversion failed; sending usage without cost")
        await self.ws.send_json(frame)

    def _append_usage_log(self, rec: UsageRec) -> None:
        row = {
            "sid": self.context.session_id,
            "t": time.time(),
            "turn": rec.turn,
            "prompt": dict(rec.prompt),
            "output": dict(rec.output),
        }
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row) + "\n")


def _default_arm(context: SessionContext) -> LiveArm:
    return AdkArm(context.agent, context.settings)


def create_app(
    settings: LiveSettings,
    db_path: str,
    instruction: str,
    log_dir: str = "data/logs",
    arm_factory: Callable[[SessionContext], LiveArm] | None = None,
    allowed_origins: list[str] | None = None,
    max_sessions: int = 2,
    max_session_s: int = 900,
) -> FastAPI:
    app = FastAPI(title="gva")
    active: set[str] = set()
    make_arm = arm_factory or _default_arm
    log_path = Path(log_dir) / "turns.jsonl"

    def reject_reason(ws: WebSocket, sid: str) -> str | None:
        origin = ws.headers.get("origin")
        port = (ws.scope.get("server") or ("", 0))[1]
        allowed = allowed_origins or [
            f"http://127.0.0.1:{port}",
            f"http://localhost:{port}",
        ]
        if origin is None or origin not in allowed:
            return "origin not allowed"
        if not SID_PATTERN.match(sid):
            return "invalid sid"
        if sid in active:
            return "sid already in use"
        if len(active) >= max_sessions:
            return "too many sessions"
        return None

    @app.websocket("/run_live")
    async def run_live(ws: WebSocket) -> None:
        await ws.accept()
        sid = ws.query_params.get("sid", "")
        reason = reject_reason(ws, sid)
        if reason:
            LOGGER.warning("rejected connection: %s", reason)
            await ws.close(code=1008)
            return
        active.add(sid)
        session_settings = (
            replace(settings, push_to_talk=True)
            if ws.query_params.get("ptt") == "1"
            else settings
        )
        context = None
        arm = None
        code = 1011
        try:
            context = build_session_context(sid, db_path, instruction, session_settings)
            arm = make_arm(context)
            await arm.start(sid)
            await ws.send_json(
                {
                    "type": "ready",
                    "sid": sid,
                    "model": config.LIVE_MODEL,
                    "in_rate": config.IN_RATE,
                    "out_rate": config.OUT_RATE,
                }
            )
            code = await Session(ws, context, arm, log_path, max_session_s).run()
        except SESSION_ERRORS:
            LOGGER.exception("session %s failed", sid)
            try:
                await ws.send_json(
                    {
                        "type": "error",
                        "code": "upstream_error",
                        "message": UPSTREAM_MESSAGE,
                    }
                )
            except SEND_ERRORS:
                LOGGER.info("client gone before the error frame")
        finally:
            # Setup can fail halfway: close whatever exists, and always give the slot back.
            if arm is not None:
                await arm.close()
            if context is not None:
                context.close()
            active.discard(sid)
        try:
            await ws.close(code=code)
        except SEND_ERRORS:
            LOGGER.info("socket already closed")

    @app.get("/healthz")
    def healthz() -> dict:
        return {"ok": True}

    @app.get("/api/work_orders")
    def work_orders() -> list[dict]:
        conn = store.connect(db_path)
        try:
            return store.list_work_orders(conn)
        finally:
            conn.close()

    @app.get("/admin")
    def admin() -> FileResponse:
        return FileResponse(WEB_DIR / "admin.html")

    @app.get("/", response_model=None)
    def index() -> FileResponse | JSONResponse:
        page = WEB_DIR / "index.html"
        if not page.exists():
            return JSONResponse(
                {"error": "the browser client is not built yet"}, status_code=404
            )
        return FileResponse(page)

    app.mount("/static", StaticFiles(directory=WEB_DIR, check_dir=False), name="static")
    return app


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m gva.server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", default="data/demo.db")
    args = parser.parse_args(argv)
    if args.host not in LOOPBACK_HOSTS:
        print(
            f"refusing to listen on {args.host}: the routes have no authentication, "
            f"so only {', '.join(LOOPBACK_HOSTS)} are allowed",
            file=sys.stderr,
        )
        return 2

    config.load_env()
    app = create_app(PRODUCT_SETTINGS, args.db, product_instruction(PRODUCT_SETTINGS))
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
