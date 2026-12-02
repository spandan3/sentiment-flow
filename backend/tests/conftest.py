import pytest
from fastapi.testclient import TestClient

from app import db as db_module
from app.config import get_settings
from app.services import storage, transcription


def _clear_caches() -> None:
    for fn in (
        get_settings,
        db_module.get_engine,
        db_module.get_sessionmaker,
        storage.get_storage,
        transcription._whisper_model,
    ):
        fn.cache_clear()


@pytest.fixture
def settings_env(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRANSCRIBER", "none")
    monkeypatch.setenv("FRONTEND_DIST", str(tmp_path / "no-dist"))
    monkeypatch.delenv("S3_BUCKET", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    _clear_caches()
    yield tmp_path
    _clear_caches()


@pytest.fixture
def client(settings_env):
    from app.main import create_app

    with TestClient(create_app()) as c:
        yield c


@pytest.fixture
def empty_client(settings_env, monkeypatch):
    monkeypatch.setenv("SEED_DEMO", "false")
    get_settings.cache_clear()
    from app.main import create_app

    with TestClient(create_app()) as c:
        yield c
