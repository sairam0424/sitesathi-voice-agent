"""Live session settings and the ADK RunConfig built from them."""

from dataclasses import dataclass
from typing import Literal

from google.adk.agents.run_config import RunConfig
from google.genai import types

from gva import config

LANGUAGE_RULE = (
    "RESPOND IN THE LANGUAGE THE USER SPOKE. MIRROR THEIR HINDI OR TAMIL AND ENGLISH MIX. "
    "YOU MUST RESPOND UNMISTAKABLY IN THAT LANGUAGE."
)

# Tuned voice-activity values (design constants, see the plan).
TUNED_SILENCE_MS = 700
TUNED_PREFIX_PADDING_MS = 20


@dataclass(frozen=True)
class LiveSettings:
    """What can vary between live sessions. The defaults never change; adopted values
    for the product live in PRODUCT_SETTINGS."""

    language_code: str | None = None
    vad_tuned: bool = False
    push_to_talk: bool = False
    search_behavior: Literal["unset", "BLOCKING", "NON_BLOCKING"] = "BLOCKING"


# T6 replaces this with the values chosen from the spike.
PRODUCT_SETTINGS = LiveSettings()


def _realtime_input_config(settings: LiveSettings) -> types.RealtimeInputConfig | None:
    if settings.push_to_talk:
        detection = types.AutomaticActivityDetection(disabled=True)
    elif settings.vad_tuned:
        detection = types.AutomaticActivityDetection(
            start_of_speech_sensitivity=types.StartSensitivity.START_SENSITIVITY_LOW,
            silence_duration_ms=TUNED_SILENCE_MS,
            prefix_padding_ms=TUNED_PREFIX_PADDING_MS,
        )
    else:
        return None
    return types.RealtimeInputConfig(automatic_activity_detection=detection)


def build_run_config(settings: LiveSettings) -> RunConfig:
    """The ADK RunConfig for one live session: audio out, both transcriptions,
    resumption, and context-window compression at the plan's trigger and target."""
    kwargs: dict = {
        "response_modalities": ["AUDIO"],
        "input_audio_transcription": types.AudioTranscriptionConfig(),
        "output_audio_transcription": types.AudioTranscriptionConfig(),
        "session_resumption": types.SessionResumptionConfig(),
        "context_window_compression": types.ContextWindowCompressionConfig(
            trigger_tokens=config.COMPRESSION_TRIGGER,
            sliding_window=types.SlidingWindow(target_tokens=config.COMPRESSION_TARGET),
        ),
    }
    if settings.language_code is not None:
        kwargs["speech_config"] = types.SpeechConfig(
            language_code=settings.language_code
        )
    realtime = _realtime_input_config(settings)
    if realtime is not None:
        kwargs["realtime_input_config"] = realtime
    return RunConfig(**kwargs)
