"""A text version of the same agent: the same prompt (without the voice-only rules), the same
three tools and the same guard object (fed text turns: any next message counts as the answer),
over a text model instead of the live model."""

import sqlite3
from dataclasses import dataclass

from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools.function_tool import FunctionTool
from google.genai import types

from gva.domain import store
from gva.domain.tools import load_prompt, make_tool_functions
from gva.live.guard import SessionGuard

# Chosen by the plan's rule from the model list on 2026-12-01: the highest
# gemini-<major>.<minor>-flash that the key can see.
TEXT_MODEL = "gemini-3.8-flash"
APP_NAME = "gva-text"
USER_ID = "tech"
SESSION_ID = "text"


@dataclass
class TextSibling:
    agent: Agent
    guard: SessionGuard
    runner: Runner
    conn: sqlite3.Connection


def build_text_agent(db_path: str) -> TextSibling:
    conn = store.connect(db_path)
    guard = SessionGuard()
    functions = make_tool_functions(conn, guard, SESSION_ID, via="text")
    tools = [
        FunctionTool(function) for function in functions.values()
    ]  # behavior stays None
    agent = Agent(
        name="gva_text",
        model=TEXT_MODEL,
        instruction=load_prompt(audio=False),
        tools=tools,
    )
    runner = Runner(
        app_name=APP_NAME,
        agent=agent,
        session_service=InMemorySessionService(),
        auto_create_session=True,
    )
    return TextSibling(agent=agent, guard=guard, runner=runner, conn=conn)


async def run_text_turn(sibling: TextSibling, text: str) -> str:
    """One user message and the agent's reply. The guard sees the user's turn end before the
    reply is produced, and the reply's audio and turn end after it, as in a voice session."""
    sibling.guard.on_event("user_turn_end")
    message = types.Content(role="user", parts=[types.Part(text=text)])
    reply: list[str] = []
    async for event in sibling.runner.run_async(
        user_id=USER_ID, session_id=SESSION_ID, new_message=message
    ):
        if event.is_final_response() and event.content:
            reply += [part.text for part in event.content.parts or [] if part.text]
    sibling.guard.on_event("audio")
    sibling.guard.on_event("turn_complete")
    return "".join(reply)
