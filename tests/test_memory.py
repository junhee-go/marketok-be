import pytest

from app.llm import LLMError, LLMResult, get_llm
from app.main import app
from app.memory import prompts
from app.memory.models import Fact

KEY = "cafe:달빛베이커리"
STORE = {"storeKey": KEY, "bizType": "cafe", "storeName": "달빛베이커리"}
PROFILE = {"product": "소금빵", "spec": "3,800원 / 망원역 5분", "strength": "", "pitch": "조용한 동네 빵집"}


class FakeLLM:
    provider = "fake"

    def __init__(self, result=None, error=None):
        self.result, self.error, self.calls = result, error, []

    async def generate_json(self, prompt, **kw):
        self.calls.append((prompt, kw))
        if self.error:
            raise self.error
        return LLMResult(self.result, "fake-1")


def use(llm):
    app.dependency_overrides[get_llm] = lambda: llm
    return llm


# ── 저장·불러오기 ──


def test_unknown_store_returns_empty_memory(client):
    r = client.get("/api/memory", params={"storeKey": "cafe:없는가게"})
    assert r.status_code == 200
    assert r.json() == {"ok": True, "found": False, "mem": {"profile": {}, "facts": [], "prefs": {}}}


def test_save_and_load_round_trip(client):
    body = {**STORE, "profile": PROFILE, "prefs": {"tones": {"다정하게": 2}, "fmts": {"card": 1}},
            "facts": [{"key": "best_time", "label": "맛있는 시간", "value": "오후 2시", "source": "qa"}]}
    assert client.post("/api/memory", json=body).status_code == 200
    mem = client.get("/api/memory", params={"storeKey": KEY}).json()
    assert mem["found"] is True
    assert mem["mem"]["profile"] == PROFILE
    assert mem["mem"]["prefs"] == {"tones": {"다정하게": 2}, "fmts": {"card": 1}}
    assert mem["mem"]["facts"] == [{"key": "best_time", "label": "맛있는 시간", "value": "오후 2시", "source": "qa"}]


def test_save_replaces_facts_so_deletes_stick(client):
    facts = [{"label": "a", "value": "1"}, {"label": "b", "value": "2"}]
    client.post("/api/memory", json={**STORE, "facts": facts})
    client.post("/api/memory", json={**STORE, "facts": facts[:1]})  # FE에서 하나 지움
    vals = [f["value"] for f in client.get("/api/memory", params={"storeKey": KEY}).json()["mem"]["facts"]]
    assert vals == ["1"]


def test_add_fact_appends_and_ignores_duplicates(client):
    client.post("/api/memory", json={**STORE, "profile": PROFILE})
    for _ in range(2):
        r = client.post("/api/memory/fact", json={**STORE, "label": "손님", "value": "테이크아웃이 많아요", "source": "qa"})
        assert r.status_code == 200
    mem = r.json()["mem"]
    assert [f["value"] for f in mem["facts"]] == ["테이크아웃이 많아요"]
    assert mem["profile"] == PROFILE  # fact 추가가 profile을 지우지 않는다


def test_add_fact_creates_store_if_missing(client):
    r = client.post("/api/memory/fact", json={**STORE, "label": "x", "value": "y"})
    assert r.json()["found"] is True
    assert client.get("/api/memory", params={"storeKey": KEY}).json()["found"] is True


def test_legacy_fact_shapes_are_accepted(client):
    facts = ["매일 아침 굽는 빵", {"q": "맛있는 시간?", "a": "오후 2시"}]
    client.post("/api/memory", json={**STORE, "facts": facts})
    got = client.get("/api/memory", params={"storeKey": KEY}).json()["mem"]["facts"]
    assert [(f["label"], f["value"]) for f in got] == [("가게 특징", "매일 아침 굽는 빵"), ("맛있는 시간?", "오후 2시")]


def test_stores_are_separate(client):
    client.post("/api/memory", json={**STORE, "profile": PROFILE})
    other = client.get("/api/memory", params={"storeKey": "food:한솥집밥"}).json()
    assert other["found"] is False


@pytest.mark.parametrize(
    "path,body",
    [
        ("/api/memory", {"bizType": "cafe"}),  # storeKey 없음
        ("/api/memory", {**STORE, "bizType": "factory"}),
        ("/api/memory/fact", {**STORE, "label": "x"}),  # value 없음
        ("/api/memory/fact", {**STORE, "label": "x", "value": ""}),
    ],
)
def test_rejects_invalid(client, path, body):
    assert client.post(path, json=body).status_code == 422


def test_get_requires_store_key(client):
    assert client.get("/api/memory").status_code == 422


# ── AI: 소개글에서 뽑기 ──


def test_extract_returns_only_this_business_fields(client):
    llm = use(FakeLLM({"product": "소금빵", "spec": "3,800원", "strength": "", "pitch": "조용해요", "extra": "버림"}))
    r = client.post("/api/memory/extract", json={"bizType": "cafe", "storeName": "달빛", "text": "망원역 빵집, 소금빵 3,800원"})
    assert r.status_code == 200
    assert r.json()["profile"] == {"product": "소금빵", "spec": "3,800원", "strength": "", "pitch": "조용해요"}
    prompt, kw = llm.calls[0]
    assert "망원역 빵집" in prompt and "재료·굽는 시간 등 강점" in prompt  # 업종별 항목 이름이 들어간다
    assert kw["deadline_seconds"] < 12  # FE가 12초에 포기


def test_extract_empty_result_is_502(client):
    use(FakeLLM({"product": "", "spec": ""}))
    r = client.post("/api/memory/extract", json={"bizType": "cafe", "text": "안녕하세요"})
    assert r.status_code == 502


def test_extract_without_key_is_503(client):
    assert client.post("/api/memory/extract", json={"text": "소개"}).status_code == 503


def test_extract_model_failure_is_502(client):
    use(FakeLLM(error=LLMError("전부 503")))
    assert client.post("/api/memory/extract", json={"text": "소개"}).status_code == 502


# ── AI: 다음 질문 ──


def test_next_question(client):
    llm = use(FakeLLM({"question": "빵이 제일 맛있는 시간은요?", "chips": ["아침", "점심", "오후", "저녁", "새벽"],
                       "key": "Best-Time!", "label": "맛있는 시간"}))
    body = {"bizType": "cafe", "storeName": "달빛", "profile": PROFILE,
            "facts": [{"label": "손님", "value": "테이크아웃이 많아요"}]}
    r = client.post("/api/memory/next-question", json=body)
    assert r.status_code == 200
    j = r.json()
    assert j["question"] == "빵이 제일 맛있는 시간은요?"
    assert j["chips"] == ["아침", "점심", "오후", "저녁"]  # 4개까지
    assert j["key"] == "besttime"  # snake_case 영문만
    prompt, kw = llm.calls[0]
    assert "테이크아웃이 많아요" in prompt  # 이미 아는 건 프롬프트에 알려준다
    assert "재료·굽는 시간 등 강점" in prompt.split("아직 비어 있는 항목:")[1]  # 빈 칸 안내
    assert kw["deadline_seconds"] < 10


def test_next_question_without_question_is_502(client):
    use(FakeLLM({"chips": ["a"]}))
    assert client.post("/api/memory/next-question", json={"bizType": "cafe"}).status_code == 502


# ── 프롬프트 도우미 ──


def test_fields_match_fe_for_all_business_types():
    for t in ["cafe", "food", "beauty", "maker", "shop", "edu"]:
        assert [f["key"] for f in prompts.fields_for(t)] == ["product", "spec", "strength", "pitch"]


def test_clean_question_dedupes_chips():
    q = prompts.clean_question({"question": "질문", "options": ["a", "a", "b"]})
    assert q["chips"] == ["a", "b"] and q["key"] == "fact"


def test_fact_model_legacy():
    assert Fact.model_validate("텍스트").value == "텍스트"
