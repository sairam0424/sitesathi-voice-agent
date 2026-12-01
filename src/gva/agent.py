"""Building the ADK voice agent and wrapping its tools."""

from collections.abc import Callable, Mapping

from google.adk.agents import Agent
from google.adk.tools.function_tool import FunctionTool
from google.genai import types

from gva import config

AGENT_NAME = "gva_voice"
_ALWAYS_BLOCKING = ("prepare_work_order", "commit_work_order")


def _behavior(name: str) -> types.Behavior | None:
    if name == "unset":
        return None
    return types.Behavior[name]


def wrap_tools(
    funcs: Mapping[str, Callable],
    search_behavior: str,
    behaviors: Mapping[str, str] | None = None,
) -> list[FunctionTool]:
    """Wrap tool functions and set each tool's behavior explicitly.

    prepare_work_order and commit_work_order are always BLOCKING (the agent must not
    claim an action before its result exists). search_knowledge uses
    `search_behavior`. Any other tool uses `behaviors[name]` if given, else BLOCKING.
    "unset" leaves the behavior as None.
    """
    tools = []
    for name, func in funcs.items():
        if name in _ALWAYS_BLOCKING:
            chosen = "BLOCKING"
        elif name == "search_knowledge":
            chosen = search_behavior
        else:
            chosen = (behaviors or {}).get(name, "BLOCKING")
        tool = FunctionTool(func)
        tool.behavior = _behavior(chosen)
        tools.append(tool)
    return tools


def build_voice_agent(tools: list[FunctionTool], instruction: str) -> Agent:
    """The voice agent, with the live model named explicitly (ADK's default is older)."""
    return Agent(
        name=AGENT_NAME,
        model=config.LIVE_MODEL,
        instruction=instruction,
        tools=tools,
    )
