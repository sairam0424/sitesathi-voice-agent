import pytest

from gva import config


@pytest.fixture(scope="session", autouse=True)
def _load_key_from_env_file():
    """Live tests need the key; load it from the git-ignored .env (never printed)."""
    config.load_env()
