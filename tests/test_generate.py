import pytest

from app.llm import LLMError, LLMResult, get_llm
from app.llm.gemini import parse_json_object
from app.main import app

POST_RESULT = {
    "slides": [{"k": "k", "t": "t", "b": "b"}] * 5,
    "hook": "퇴근길 10분, 따뜻한 소금빵",
    "caption": "첫 줄\n둘째 줄",
    "tags": ["동네빵집"],
    "shots": [{"title": "손", "tip": "가까이"}] * 3,
}
CHAT_RESULT = {"say": "카드로 정리해봤어요", "ui": {"Column": {"children": []}}}


class FakeLLM:
    provider = "fake"

    def __init__(self, result=None, error=None):
        self.result, self.error, self.prompts, self.calls = result, error, [], []

    async def generate_json(self, prompt, **kw):
        self.prompts.append(prompt)
        self.calls.append(kw)
        if self.error:
            raise self.error
        return LLMResult(self.result, "fake-1")


def use(llm):
    app.dependency_overrides[get_llm] = lambda: llm
    return llm


def gen(client, **body):
    return client.post("/api/generate", json=body)


def test_no_api_key_returns_503(client):
    r = gen(client, kind="post", prompt="문구 써줘")
    assert r.status_code == 503


def test_post_is_generated_and_saved(client):
    llm = use(FakeLLM(POST_RESULT))
    meta = {"bizType": "cafe", "storeName": "달빛베이커리", "channels": ["insta", "place"],
            "contentType": "behind", "tone": "다정하게", "variant": 2}
    r = gen(client, kind="post", prompt="문구 써줘", meta=meta)
    assert r.status_code == 200
    body = r.json()
    assert body["result"] == POST_RESULT
    assert body["provider"] == "fake" and body["model"] == "fake-1"
    assert llm.prompts == ["문구 써줘"]

    listed = client.get("/api/posts").json()
    assert len(listed) == 1
    item = listed[0]
    assert item["id"] == body["postId"]
    assert item["storeName"] == "달빛베이커리"
    assert item["channels"] == ["insta", "place"]
    assert item["hook"] == POST_RESULT["hook"]
    assert "prompt" not in item  # 목록은 요약만

    full = client.get(f"/api/posts/{body['postId']}").json()
    assert full["result"] == POST_RESULT
    assert full["prompt"] == "문구 써줘"
    assert full["meta"]["variant"] == 2  # 아직 컬럼이 없는 필드도 meta에 남는다


def test_chat_is_not_saved(client):
    use(FakeLLM(CHAT_RESULT))
    r = gen(client, kind="chat", prompt="손님이 안 와요")
    assert r.status_code == 200
    assert r.json()["result"] == CHAT_RESULT
    assert r.json()["postId"] is None
    assert client.get("/api/posts").json() == []


def test_llm_error_returns_502(client):
    use(FakeLLM(error=LLMError("시간 초과")))
    r = gen(client, kind="post", prompt="문구 써줘")
    assert r.status_code == 502
    assert client.get("/api/posts").json() == []


@pytest.mark.parametrize(
    "kind,result",
    [
        ("post", {"hook": "훅만 있음"}),
        ("post", CHAT_RESULT),
        ("post", {"title": "제목만", "sections": []}),
        ("chat", {"say": "ui 없음"}),
        ("chat", POST_RESULT),
        ("report", {"headline": "h", "items": []}),
        ("report", POST_RESULT),
    ],
)
def test_wrong_shape_returns_502_and_is_not_saved(client, kind, result):
    use(FakeLLM(result))
    assert gen(client, kind=kind, prompt="p").status_code == 502
    assert client.get("/api/posts").json() == []


@pytest.mark.parametrize(
    "body",
    [
        {"prompt": "p"},
        {"kind": "image", "prompt": "p"},
        {"kind": "post", "prompt": ""},
        {"kind": "post", "prompt": "p", "image": "https://example.com/a.jpg"},
    ],
)
def test_rejects_invalid_request(client, body):
    use(FakeLLM(POST_RESULT))
    assert client.post("/api/generate", json=body).status_code == 422


def test_post_not_found(client):
    assert client.get("/api/posts/999").status_code == 404


def test_posts_are_newest_first_and_paginated(client):
    use(FakeLLM(POST_RESULT))
    ids = [gen(client, kind="post", prompt=f"p{i}").json()["postId"] for i in range(3)]
    assert [p["id"] for p in client.get("/api/posts").json()] == ids[::-1]
    assert [p["id"] for p in client.get("/api/posts?limit=1&offset=1").json()] == [ids[1]]


class TestParseJson:
    def test_plain(self):
        assert parse_json_object('{"a": 1}') == {"a": 1}

    def test_code_fence(self):
        assert parse_json_object('```json\n{"a": 1}\n```') == {"a": 1}

    @pytest.mark.parametrize("text", ["", None, "안녕하세요", "[1, 2]"])
    def test_rejects(self, text):
        with pytest.raises(LLMError):
            parse_json_object(text)


BLOG_RESULT = {"title": "퇴근길 소금빵 이야기", "sections": [{"h": "소제목", "p": "본문"}], "tags": ["빵"]}
REPORT_RESULT = {"headline": "저장이 늘었어요", "items": [{"label": "도달", "text": "..."}]}


def test_blog_post_is_saved_with_title_as_hook(client):
    use(FakeLLM(BLOG_RESULT))
    r = gen(client, kind="post", prompt="블로그 써줘")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert client.get("/api/posts").json()[0]["hook"] == "퇴근길 소금빵 이야기"


def test_report_kind(client):
    llm = use(FakeLLM(REPORT_RESULT))
    r = gen(client, kind="report", prompt="분석해줘", meta={"storeKey": "cafe:달빛"})
    assert r.status_code == 200
    assert r.json()["result"] == REPORT_RESULT
    assert r.json()["postId"] is None  # 게시물만 기록
    assert llm.calls[0]["temperature"] == 0.7


def test_chat_uses_lower_temperature(client):
    llm = use(FakeLLM(CHAT_RESULT))
    gen(client, kind="chat", prompt="p")
    assert llm.calls[0]["temperature"] == 0.5


def test_image_is_passed_but_not_stored(client):
    llm = use(FakeLLM(POST_RESULT))
    img = "data:image/jpeg;base64,/9j/4AAQ"
    r = gen(client, kind="post", prompt="p", image=img)
    assert llm.calls[0]["image"] == img
    full = client.get(f"/api/posts/{r.json()['postId']}").json()
    assert "image" not in full["meta"] and img not in str(full)


def test_nested_meta_from_new_fe_fills_columns(client):
    """팀원 FE는 meta를 {storeKey, facts, prefs, biz:{type,name}, post:{type,tone}} 로 보낸다."""
    use(FakeLLM(POST_RESULT))
    meta = {
        "storeKey": "cafe:달빛베이커리",
        "facts": [{"label": "대표 메뉴", "value": "소금빵"}],
        "prefs": {"tones": {"다정하게": 2}},
        "biz": {"type": "cafe", "name": "달빛베이커리", "worries": []},
        "post": {"type": "behind", "tone": "다정하게", "fmt": "card"},
    }
    pid = gen(client, kind="post", prompt="p", meta=meta).json()["postId"]
    item = client.get("/api/posts").json()[0]
    assert (item["storeKey"], item["bizType"], item["storeName"], item["contentType"], item["tone"]) == (
        "cafe:달빛베이커리", "cafe", "달빛베이커리", "behind", "다정하게",
    )
    assert client.get(f"/api/posts/{pid}").json()["meta"]["facts"][0]["value"] == "소금빵"
