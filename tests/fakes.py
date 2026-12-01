"""Test doubles shared by the server and WsArm tests."""

import asyncio
import time

from gva.live.bridge import BridgeEvent


class FakeArm:
    """A LiveArm that replays scripted events and records what the server sends it.

    Events are emitted from inside the server's own event loop (at start, or when the
    server calls mark_user_turn_end or mark_user_speech_start), never from a test thread.
    """

    def __init__(
        self,
        context=None,
        *,
        startup=(),
        on_turn_end=(),
        on_speech_start=(),
        prepare_draft=None,
    ):
        self.context = context
        self.startup = list(startup)
        self.on_turn_end = list(on_turn_end)
        self.on_speech_start = list(on_speech_start)
        self.prepare_draft = prepare_draft
        self.out: asyncio.Queue = asyncio.Queue()
        self.pcm: list[bytes] = []
        self.speech_starts = 0
        self.turn_ends: list[int] = []
        self.activity: list[str] = []
        self.started = None
        self.closed = False

    def _emit(self, batch):
        for kind, data in batch:
            self.out.put_nowait(BridgeEvent(kind, time.monotonic(), data))

    async def start(self, session_id):
        self.started = session_id
        if self.prepare_draft and self.context is not None:
            self.context.guard.note_prepared(self.prepare_draft)
        self._emit(self.startup)

    async def send_pcm(self, chunk):
        self.pcm.append(chunk)

    async def mark_user_speech_start(self):
        self.speech_starts += 1
        self._emit(self.on_speech_start)

    async def mark_user_turn_end(self, speech_end_offset_ms=0):
        self.turn_ends.append(speech_end_offset_ms)
        self._emit(self.on_turn_end)

    async def activity_start(self):
        self.activity.append("start")

    async def activity_end(self):
        self.activity.append("end")

    async def events(self):
        while True:
            event = await self.out.get()
            if event is None:
                return
            yield event

    async def close(self):
        if not self.closed:
            self.closed = True
            await self.out.put(None)
