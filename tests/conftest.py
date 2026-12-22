import pytest
from fastapi.testclient import TestClient

from app.config import get_settings


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("GEMINI_API_KEY", "")  # .env에 실제 키가 있어도 테스트에서는 쓰지 않는다
    get_settings.cache_clear()
    from app import ratelimit
    from app.main import app

    ratelimit.reset()

    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    get_settings.cache_clear()
