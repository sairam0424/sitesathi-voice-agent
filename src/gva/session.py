"""Compose one voice session: a database connection, one guard, the tools and the agent."""

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from google.adk.agents import Agent

from gva import config
from gva.agent import build_voice_agent, wrap_tools
from gva.domain import store
from gva.domain.tools import load_prompt, make_tool_functions
from gva.live.guard import SessionGuard
from gva.live.runconfig import LANGUAGE_RULE, PRODUCT_SETTINGS, LiveSettings


@dataclass
class SessionContext:
    session_id: str
    settings: LiveSettings
    guard: SessionGuard
    conn: sqlite3.Connection
    tools: dict[str, Callable]
    agent: Agent

    def close(self) -> None:
        self.conn.close()


def build_session_context(
    session_id: str,
    db_path: str,
    instruction: str,
    settings: LiveSettings,
    via: Literal["voice", "text", "mcp"] = "voice",
) -> SessionContext:
    """One connection and one guard per session, shared by the tools and the caller."""
    conn = store.connect(db_path)
    guard = SessionGuard()
    functions = make_tool_functions(conn, guard, session_id, via)
    agent = build_voice_agent(wrap_tools(functions, config.SEARCH_TOOL_BEHAVIOR), instruction)
    return SessionContext(session_id, settings, guard, conn, functions, agent)


def product_instruction(
    settings: LiveSettings = PRODUCT_SETTINGS, audio: bool = True
) -> str:
    """The product prompt; the language rule is added only when a language code is set."""
    rule = LANGUAGE_RULE if settings.language_code is not None else None
    return load_prompt(audio=audio, language_rule=rule)
