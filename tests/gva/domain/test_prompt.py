"""The voice prompt and the three tool functions the model sees."""

import asyncio
import re

import pytest

from gva.domain import seed, store
from gva.domain import tools as domain_tools
from gva.live.runconfig import LANGUAGE_RULE

MARKERS = ("<!-- AUDIO-ONLY -->", "<!-- /AUDIO-ONLY -->")


class FakeGate:
    epoch = 0

    def note_prepared(self, draft_id):
        return None


@pytest.fixture
def conn(tmp_path):
    path = tmp_path / "t.db"
    seed.build(str(path))
    connection = store.connect(str(path))
    yield connection
    connection.close()


def raw_prompt():
    return domain_tools.PROMPT_PATH.read_text(encoding="utf-8")


def test_prompt_under_600_words():
    assert len(domain_tools.load_prompt().split()) <= 600
    assert len(raw_prompt().split()) <= 620  # the raw file adds only the two markers' words


def test_exactly_three_tools(conn):
    functions = domain_tools.make_tool_functions(conn, FakeGate(), "s1")
    assert set(functions) == {"search_knowledge", "prepare_work_order", "commit_work_order"}
    assert len(functions) == 3
    for function in functions.values():
        assert asyncio.iscoroutinefunction(function)
        assert "Args:" in function.__doc__


def test_prompt_has_character_confirmation_rule():
    assert "one character at a time" in domain_tools.load_prompt(audio=True)


def test_load_prompt_strips_audio_only_blocks_and_applies_language_rule():
    voice = domain_tools.load_prompt(audio=True)
    text = domain_tools.load_prompt(audio=False)
    for marker in MARKERS:
        assert marker not in voice and marker not in text
    assert "one character at a time" not in text  # voice-only rule removed
    assert "exactly as the readback field" not in text  # the voice-only read-back wording
    assert voice.startswith("LANGUAGE: mirror")

    ruled = domain_tools.load_prompt(audio=True, language_rule=LANGUAGE_RULE)
    assert LANGUAGE_RULE in ruled
    assert "LANGUAGE: mirror" not in ruled
    assert ruled.count("RESPOND IN THE LANGUAGE") == 1


def test_prompt_has_no_brace_tokens():
    for text in (raw_prompt(), domain_tools.load_prompt(), domain_tools.load_prompt(audio=False)):
        assert not re.search(r"[{}]", text)
