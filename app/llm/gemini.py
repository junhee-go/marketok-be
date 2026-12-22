"""Gemini 호출. 모델 목록을 앞에서부터 시도하고, 막히면 다음 모델로 넘어간다.

무료 등급에서는 "사용량 많음(503)"이 자주 나서, 모델 하나만 쓰면 시연 중 AI가 자주 꺼진다.
"""

import asyncio
import json
import logging
import time
from functools import lru_cache
from typing import Any

from google import genai
from google.genai import errors, types

from . import LLMError, LLMResult

log = logging.getLogger(__name__)

# 이 코드면 다음 모델로 넘어간다. 그 밖의 4xx(키 오류 등)는 어느 모델이든 같으니 바로 실패한다.
RETRY_NEXT = {404, 429, 500, 502, 503, 504}
# 모델을 잠시 건너뛸 시간(초). 404(서비스 종료)는 서버를 다시 켤 때까지, 429(한도 초과)는 1분.
SKIP_SECONDS = {404: float("inf"), 429: 60.0}
MIN_ATTEMPT_SECONDS = 2.0  # 남은 시간이 이보다 적으면 새 모델을 시도하지 않는다

_skip_until: dict[str, float] = {}


@lru_cache
def _client(api_key: str) -> genai.Client:
    return genai.Client(api_key=api_key)


class GeminiClient:
    provider = "gemini"

    def __init__(
        self,
        api_key: str,
        models: list[str],
        deadline_seconds: float = 25.0,
        per_model_seconds: float = 12.0,
    ):
        if not models:
            raise ValueError("모델이 하나 이상 있어야 해요")
        self.models = models
        self.deadline_seconds = deadline_seconds
        # 한 모델이 응답 없이 붙잡고 있으면 남은 시간을 다 써 버려서 뒤 모델을 못 써 본다
        self.per_model_seconds = per_model_seconds
        self._api_key = api_key

    async def _call(self, model: str, prompt: str) -> str | None:
        res = await _client(self._api_key).aio.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        return res.text

    async def generate_json(self, prompt: str) -> LLMResult:
        start = time.monotonic()
        tried: list[str] = []
        for model in self.models:
            if _skip_until.get(model, 0) > time.monotonic():
                continue
            left = self.deadline_seconds - (time.monotonic() - start)
            if left < MIN_ATTEMPT_SECONDS:
                tried.append("(시간 초과로 중단)")
                break
            try:
                text = await asyncio.wait_for(self._call(model, prompt), timeout=min(left, self.per_model_seconds))
                return LLMResult(parse_json_object(text), model)
            except errors.APIError as e:
                if e.code not in RETRY_NEXT:
                    raise LLMError(f"Gemini 호출 실패({model}): {e.code} {e.message}") from e
                if e.code in SKIP_SECONDS:
                    _skip_until[model] = time.monotonic() + SKIP_SECONDS[e.code]
                tried.append(f"{model}:{e.code}")
            except TimeoutError:
                tried.append(f"{model}:시간초과")
            except LLMError as e:  # JSON이 아닌 응답
                tried.append(f"{model}:JSON아님")
                log.info("Gemini %s 응답 형식 오류: %s", model, e)
            except Exception as e:  # 네트워크 오류 등
                tried.append(f"{model}:{type(e).__name__}")
            log.info("Gemini %s 실패, 다음 모델로", tried[-1])
        raise LLMError(f"모든 Gemini 모델이 실패했어요: {', '.join(tried) or '시도할 모델 없음'}")


def parse_json_object(text: str | None) -> dict[str, Any]:
    """모델 응답에서 JSON 객체를 꺼낸다. ```json 코드블록으로 감싼 경우도 받아준다."""
    if not text:
        raise LLMError("모델 응답이 비어 있어요")
    s = text.strip()
    if s.startswith("```"):
        s = s.split("\n", 1)[1] if "\n" in s else ""
        s = s.rsplit("```", 1)[0]
    try:
        data = json.loads(s)
    except json.JSONDecodeError as e:
        raise LLMError(f"모델 응답이 JSON이 아니에요: {e}") from e
    if not isinstance(data, dict):
        raise LLMError("모델 응답이 JSON 객체가 아니에요")
    return data
