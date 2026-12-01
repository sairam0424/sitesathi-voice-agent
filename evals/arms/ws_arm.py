"""WsArm drives the local server over its WebSocket, and spawn_server starts one in-process.

The product evaluation uses both: one server per trial, so each trial's before and after
database snapshots are isolated, and the same wire protocol the browser speaks.
"""

import asyncio
import json
import shutil
import socket
import tempfile
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import uvicorn
from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import ConnectionClosed

from gva.costs import UsageRec
from gva.live.bridge import BridgeEvent
from gva.live.runconfig import PRODUCT_SETTINGS
from gva.server import create_app
from gva.session import product_instruction

STARTUP_TIMEOUT_S = 15.0
JSON_EVENTS = {
    "input_transcript": ("text", "finished"),
    "output_transcript": ("text", "finished"),
    "tool_call": ("id", "name", "args"),
    "tool_result": ("id", "name", "result"),
    "error": ("code", "message"),
}


class WsArm:
    """A LiveArm over the server's WebSocket. `ready` and `latency` frames are kept as
    attributes rather than events, and `close_code` holds the final close code."""

    def __init__(self, url: str, origin: str, ptt: bool = False) -> None:
        self.url, self.origin, self.ptt = url, origin, ptt
        self.ready: dict | None = None
        self.latency: dict | None = None
        self.close_code: int | None = None
        self._ws: ClientConnection | None = None
        self._closed = False

    async def start(self, session_id: str) -> None:
        query = f"sid={session_id}" + ("&ptt=1" if self.ptt else "")
        separator = "&" if "?" in self.url else "?"
        self._ws = await connect(
            f"{self.url}{separator}{query}", origin=self.origin, max_size=None
        )

    async def _control(self, action: str, **fields: Any) -> None:
        await self._ws.send(json.dumps({"type": "control", "action": action, **fields}))

    async def send_pcm(self, chunk: bytes) -> None:
        await self._ws.send(chunk)

    async def mark_user_speech_start(self) -> None:
        await self._control("user_speech_start")

    async def mark_user_turn_end(self, speech_end_offset_ms: int = 0) -> None:
        await self._control("user_turn_end", speech_end_offset_ms=speech_end_offset_ms)

    async def activity_start(self) -> None:
        await self._control("unmute")

    async def activity_end(self) -> None:
        await self._control("mute")

    def _to_event(self, message: str | bytes) -> BridgeEvent | None:
        now = time.monotonic()
        if isinstance(message, bytes):
            return BridgeEvent("audio", now, message)
        frame = json.loads(message)
        kind = frame.get("type")
        if kind == "ready":
            self.ready = frame
        elif kind == "latency":
            self.latency = frame
        elif kind in ("interrupted", "turn_complete"):
            return BridgeEvent(kind, now, None)
        elif kind == "usage":
            rec = frame["rec"]
            usage = UsageRec(turn=rec["turn"], prompt=rec["prompt"], output=rec["output"])
            return BridgeEvent("usage", now, usage)
        elif kind in JSON_EVENTS:
            return BridgeEvent(kind, now, {key: frame[key] for key in JSON_EVENTS[kind]})
        return None

    async def events(self) -> AsyncIterator[BridgeEvent]:
        try:
            async for message in self._ws:
                event = self._to_event(message)
                if event is not None:
                    yield event
        except ConnectionClosed:
            pass
        finally:
            self.close_code = self._ws.close_code

    async def close(self) -> None:
        if self._closed or self._ws is None:
            return
        self._closed = True
        try:
            await self._control("end")
        except ConnectionClosed:
            pass
        await self._ws.close()
        self.close_code = self._ws.close_code


@dataclass(frozen=True)
class ServerHandle:
    url: str
    origin: str
    db_path: str
    log_dir: str
    stop: Callable[[], Awaitable[None]]


async def spawn_server(
    db_template: str,
    port: int | None = None,
    log_dir: str | None = None,
    arm_factory: Callable | None = None,
    instruction: str | None = None,
) -> ServerHandle:
    """Copy the seeded template to a fresh file and serve it on a loopback port.

    The socket is bound first, so an ephemeral port is known before the app starts.
    """
    workdir = Path(tempfile.mkdtemp(prefix="gva-server-"))
    db_path = workdir / "run.db"
    shutil.copyfile(db_template, db_path)
    logs = log_dir or str(workdir / "logs")

    sock = socket.socket()
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", port or 0))
    sock.listen()
    bound = sock.getsockname()[1]

    app = create_app(
        PRODUCT_SETTINGS,
        str(db_path),
        instruction or product_instruction(PRODUCT_SETTINGS),
        log_dir=logs,
        arm_factory=arm_factory,
    )
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    task = asyncio.create_task(server.serve(sockets=[sock]))

    deadline = time.monotonic() + STARTUP_TIMEOUT_S
    while not server.started:
        if task.done() or time.monotonic() > deadline:
            sock.close()
            raise RuntimeError("the local server did not start")
        await asyncio.sleep(0.02)

    async def stop() -> None:
        server.should_exit = True
        await task
        sock.close()

    return ServerHandle(
        url=f"ws://127.0.0.1:{bound}/run_live",
        origin=f"http://127.0.0.1:{bound}",
        db_path=str(db_path),
        log_dir=logs,
        stop=stop,
    )
