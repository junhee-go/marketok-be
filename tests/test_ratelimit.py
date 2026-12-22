import pytest

from app import ratelimit
from app.config import get_settings
from app.llm import LLMResult, get_llm
from app.main import app


class OkLLM:
    provider = "fake"

    async def generate_json(self, prompt, **kw):
        return LLMResult({"hook": "h", "caption": "c"}, "fake-1")


@pytest.fixture
def limited(client, monkeypatch):
    monkeypatch.setenv("AI_RATE_LIMIT_PER_MINUTE", "2")
    monkeypatch.setenv("API_RATE_LIMIT_PER_MINUTE", "3")
    get_settings.cache_clear()
    ratelimit.reset()
    app.dependency_overrides[get_llm] = lambda: OkLLM()
    return client


def test_ai_endpoints_are_limited_per_minute(limited):
    body = {"kind": "post", "prompt": "p"}
    assert [limited.post("/api/generate", json=body).status_code for _ in range(3)] == [200, 200, 429]
    r = limited.post("/api/generate", json=body)
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0


def test_ai_limit_is_shared_across_ai_endpoints(limited):
    assert limited.post("/api/generate", json={"kind": "post", "prompt": "p"}).status_code == 200
    assert limited.post("/api/generate", json={"kind": "post", "prompt": "p"}).status_code == 200
    # 같은 IP의 AI 한도를 다 썼으니 extract도 막힌다 (FE는 자체 규칙으로 대신)
    assert limited.post("/api/memory/extract", json={"text": "t"}).status_code == 429


def test_other_endpoints_have_their_own_limit(limited):
    codes = [limited.post("/api/channels", json={"bizType": "cafe"}).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


def test_health_is_never_limited(limited):
    assert all(limited.get("/api/health").status_code == 200 for _ in range(10))


def test_zero_disables_limit(client, monkeypatch):
    monkeypatch.setenv("API_RATE_LIMIT_PER_MINUTE", "0")
    get_settings.cache_clear()
    assert all(client.post("/api/channels", json={"bizType": "cafe"}).status_code == 200 for _ in range(5))
