import pytest

from gva import config

FLAGS = ("GOOGLE_GENAI_USE_ENTERPRISE", "GOOGLE_GENAI_USE_VERTEXAI")


def test_load_env_rejects_vertex_flags(monkeypatch):
    # Keep the test hermetic: never read the real .env file.
    monkeypatch.setattr(config, "load_dotenv", lambda *a, **k: False)
    for name in FLAGS:
        monkeypatch.delenv(name, raising=False)

    config.load_env()  # nothing set: fine

    for name in FLAGS:
        for value in ("1", "true", "TRUE", "Yes"):
            monkeypatch.setenv(name, value)
            with pytest.raises(RuntimeError):
                config.load_env()
        for value in ("0", "false", ""):
            monkeypatch.setenv(name, value)
            config.load_env()  # explicit "off" values are allowed
        monkeypatch.delenv(name, raising=False)
