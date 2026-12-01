from google.genai import types

from evals.profiles import LANGUAGE_RULE, SPIKE_INSTRUCTION, VARIANTS
from gva import config
from gva.agent import build_voice_agent
from gva.live.runconfig import PRODUCT_SETTINGS, LiveSettings, build_run_config


def test_run_config_fields():
    run_config = build_run_config(LiveSettings())
    assert [str(m).split(".")[-1] for m in run_config.response_modalities] == ["AUDIO"]
    assert run_config.input_audio_transcription is not None
    assert run_config.output_audio_transcription is not None
    assert run_config.session_resumption is not None
    compression = run_config.context_window_compression
    assert compression.trigger_tokens == config.COMPRESSION_TRIGGER == 25000
    assert compression.sliding_window.target_tokens == config.COMPRESSION_TARGET == 8000
    assert run_config.speech_config is None
    assert run_config.realtime_input_config is None
    assert PRODUCT_SETTINGS == LiveSettings()  # until T6 adopts other values


def test_model_is_explicit():
    agent = build_voice_agent([], "be brief")
    assert agent.model == config.LIVE_MODEL == "gemini-3.8-live"
    assert agent.name == "gva_voice"


def test_variants_differ_only_in_language():
    (v1_settings, v1_text), (v2_settings, v2_text) = VARIANTS["V1"], VARIANTS["V2"]
    assert v1_settings.language_code is None
    assert v2_settings.language_code == "en-IN"
    assert (
        v1_settings.vad_tuned,
        v1_settings.push_to_talk,
        v1_settings.search_behavior,
    ) == (
        v2_settings.vad_tuned,
        v2_settings.push_to_talk,
        v2_settings.search_behavior,
    )
    assert v1_text == SPIKE_INSTRUCTION
    assert v2_text == SPIKE_INSTRUCTION + " " + LANGUAGE_RULE
    assert build_run_config(v2_settings).speech_config.language_code == "en-IN"


def test_push_to_talk_disables_automatic_detection():
    ptt = build_run_config(LiveSettings(push_to_talk=True)).realtime_input_config
    assert ptt.automatic_activity_detection.disabled is True

    tuned = build_run_config(LiveSettings(vad_tuned=True)).realtime_input_config
    detection = tuned.automatic_activity_detection
    assert (
        detection.start_of_speech_sensitivity
        == types.StartSensitivity.START_SENSITIVITY_LOW
    )
    assert detection.silence_duration_ms == 700
    assert detection.prefix_padding_ms == 20
    assert not detection.disabled
