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


def test_load_env_reads_only_the_repository_env_file(monkeypatch, tmp_path):
    # load_dotenv() with no path searches the current directory and every parent, so a stray
    # .env higher up could silently supply a different key. The path must be the repository's.
    from pathlib import Path

    seen = []
    monkeypatch.setattr(config, "load_dotenv", lambda path=None, **kwargs: seen.append(path) or False)
    for name in FLAGS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)

    config.load_env()

    assert seen == [config.ENV_PATH]
    assert config.ENV_PATH == Path(config.__file__).resolve().parents[2] / ".env"
