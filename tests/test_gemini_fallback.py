import asyncio

import pytest
from google.genai import errors

from app.llm import LLMError
from app.llm import gemini
from app.llm.gemini import GeminiClient

OK = '{"hook": "h", "caption": "c"}'


def api_error(code):
    cls = errors.ServerError if code >= 500 else errors.ClientError
    return cls(code, {"error": {"code": code, "message": f"err {code}", "status": "X"}})


class ScriptedClient(GeminiClient):
    """모델별로 정해 둔 결과(문자열, 예외, 또는 지연 초)를 돌려준다."""

    def __init__(self, script, models=None, deadline_seconds=25.0, per_model_seconds=12.0):
        super().__init__("k", models or list(script), deadline_seconds, per_model_seconds)
        self.script, self.calls = script, []

    async def _call(self, model, contents, temperature):
        self.calls.append(model)
        self.last = (contents, temperature)
        r = self.script[model]
        if isinstance(r, float):
            await asyncio.sleep(r)
            return OK
        if isinstance(r, Exception):
            raise r
        return r


@pytest.fixture(autouse=True)
def clear_skips():
    gemini._skip_until.clear()
    yield
    gemini._skip_until.clear()


def run(c, prompt="p"):
    return asyncio.run(c.generate_json(prompt))


def test_first_model_wins():
    c = ScriptedClient({"a": OK, "b": OK})
    assert run(c).model == "a"
    assert c.calls == ["a"]


@pytest.mark.parametrize("code", [404, 429, 500, 503, 504])
def test_falls_through_on_retryable_errors(code):
    c = ScriptedClient({"a": api_error(code), "b": OK})
    r = run(c)
    assert (r.model, r.data) == ("b", {"hook": "h", "caption": "c"})
    assert c.calls == ["a", "b"]


@pytest.mark.parametrize("code", [400, 401, 403])
def test_key_errors_fail_immediately(code):
    c = ScriptedClient({"a": api_error(code), "b": OK})
    with pytest.raises(LLMError):
        run(c)
    assert c.calls == ["a"]


def test_non_json_falls_through():
    c = ScriptedClient({"a": "안녕하세요", "b": OK})
    assert run(c).model == "b"


def test_all_fail_lists_attempts():
    c = ScriptedClient({"a": api_error(503), "b": api_error(429)})
    with pytest.raises(LLMError, match="a:503, b:429"):
        run(c)


def test_retired_model_is_skipped_next_time():
    c = ScriptedClient({"a": api_error(404), "b": OK})
    run(c)
    c.calls.clear()
    run(c)
    assert c.calls == ["b"]


def test_busy_model_is_tried_again_next_time():
    c = ScriptedClient({"a": api_error(503), "b": OK})
    run(c)
    c.calls.clear()
    run(c)
    assert c.calls == ["a", "b"]


def test_slow_model_is_cut_off_and_next_is_tried():
    # 데드라인 3초: a가 10초 걸리면 3초에 끊긴다. b를 시도할 시간(2초)이 안 남아 실패
    c = ScriptedClient({"a": 10.0, "b": OK}, deadline_seconds=3.0)
    with pytest.raises(LLMError, match="a:시간초과"):
        run(c)


def test_deadline_leaves_time_for_next_model():
    # a가 바로 503이면 b를 시도할 시간이 충분하다
    c = ScriptedClient({"a": api_error(503), "b": 0.1}, deadline_seconds=3.0)
    assert run(c).model == "b"


def test_hanging_model_does_not_eat_whole_deadline():
    # a가 응답 없이 붙잡고 있어도 1초에 끊고 b를 시도한다
    c = ScriptedClient({"a": 10.0, "b": OK}, deadline_seconds=5.0, per_model_seconds=1.0)
    c.script["a"] = 10.0
    r = run(c)
    assert r.model == "b"
    assert c.calls == ["a", "b"]


def test_per_call_deadline_is_shorter():
    # 클라이언트 기본 25초여도, 이번 호출만 1.5초로 줄이면 2초 걸리는 모델은 끊긴다
    c = ScriptedClient({"a": 2.0}, deadline_seconds=25.0)
    with pytest.raises(LLMError):
        asyncio.run(c.generate_json("p", deadline_seconds=1.5))


def test_image_and_temperature_are_sent():
    import base64
    png = "data:image/png;base64," + base64.b64encode(b"\x89PNG fake").decode()
    c = ScriptedClient({"a": OK})
    asyncio.run(c.generate_json("p", image=png, temperature=0.3))
    contents, temperature = c.last
    assert temperature == 0.3
    assert contents[-1] == "p" and len(contents) == 2
    assert contents[0].inline_data.mime_type == "image/png"


def test_bad_image_is_rejected():
    c = ScriptedClient({"a": OK})
    with pytest.raises(LLMError, match="base64"):
        asyncio.run(c.generate_json("p", image="data:image/png;base64,@@@"))


def test_short_deadline_still_tries_second_model():
    # 마감 5초: 첫 모델이 멈춰도 절반(2.5초)에서 끊고 다음 모델로 넘어간다
    c = ScriptedClient({"a": 10.0, "b": OK}, deadline_seconds=25.0, per_model_seconds=12.0)
    out = asyncio.run(c.generate_json("p", deadline_seconds=5.0))
    assert out.model == "b"
