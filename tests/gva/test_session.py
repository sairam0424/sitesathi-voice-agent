"""Session composition: one guard shared by the tools and the caller."""

from gva import session
from gva.domain import seed
from gva.live.runconfig import LANGUAGE_RULE, PRODUCT_SETTINGS, LiveSettings


async def test_context_shares_one_guard_between_tools_and_caller(tmp_path):
    db = tmp_path / "t.db"
    seed.build(str(db))
    context = session.build_session_context("s1", str(db), "be brief", PRODUCT_SETTINGS)
    try:
        assert set(context.tools) == {"search_knowledge", "prepare_work_order", "commit_work_order"}
        assert context.agent.name == "gva_voice"
        result = await context.tools["prepare_work_order"]("CH-2", "low pressure alarm", "P2")

        # The guard the caller feeds events to is the one the tool registered the draft with.
        context.guard.on_event("audio")
        context.guard.on_event("turn_complete")
        refusal = context.guard.authorize_commit(result["draft_id"])
        assert refusal is not None and refusal.reason == "awaiting_user_turn"
    finally:
        context.close()


def test_product_instruction_applies_language_rule_only_when_language_code_is_set():
    plain = session.product_instruction(LiveSettings(language_code=None))
    assert LANGUAGE_RULE not in plain and plain.startswith("LANGUAGE: mirror")

    ruled = session.product_instruction(LiveSettings(language_code="en-IN"))
    assert LANGUAGE_RULE in ruled and "LANGUAGE: mirror" not in ruled

    text = session.product_instruction(LiveSettings(), audio=False)
    assert "one character at a time" not in text
