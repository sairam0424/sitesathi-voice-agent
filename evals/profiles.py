"""The Tuesday spike's prompt and the two language variants it compares."""

from gva.live.runconfig import LANGUAGE_RULE, LiveSettings

SPIKE_INSTRUCTION = (
    "You are a voice assistant for equipment technicians. Be concise. "
    "Reply in the language the user spoke. When the user reports a fault, "
    "call log_fault with the asset tag, a short English fault summary and a "
    "priority of P1, P2 or P3."
)

# V1 is the baseline: no language code, a short neutral prompt.
# V2 sets en-IN and adds an explicit "respond in the user's language" rule.
VARIANTS = {
    "V1": (
        LiveSettings(
            language_code=None,
            vad_tuned=False,
            push_to_talk=False,
            search_behavior="BLOCKING",
        ),
        SPIKE_INSTRUCTION,
    ),
    "V2": (
        LiveSettings(language_code="en-IN"),
        SPIKE_INSTRUCTION + " " + LANGUAGE_RULE,
    ),
}

__all__ = ["LANGUAGE_RULE", "SPIKE_INSTRUCTION", "VARIANTS"]
