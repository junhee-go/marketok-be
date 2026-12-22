"""Gemini 호출. 모델 목록을 앞에서부터 시도하고, 막히면 다음 모델로 넘어간다.

무료 등급에서는 "사용량 많음(503)"이 자주 나서, 모델 하나만 쓰면 시연 중 AI가 자주 꺼진다.
"""

import asyncio
import base64
import binascii
import json
import re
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
# 한 모델에 전체 시간의 이 비율까지만 쓴다. 마감이 짧은 호출(가게 정보 뽑기 11초 등)에서
# 첫 모델이 응답 없이 멈춰도 다음 모델을 시도할 시간을 남기려고.
ATTEMPT_SHARE = 0.5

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

    async def _call(self, model: str, contents: list, temperature: float | None) -> str | None:
        res = await _client(self._api_key).aio.models.generate_content(
            model=model,
            contents=contents,
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=temperature),
        )
        return res.text

    async def generate_json(
        self,
        prompt: str,
        *,
        image: str | None = None,
        temperature: float | None = None,
        deadline_seconds: float | None = None,
    ) -> LLMResult:
        contents: list = [prompt]
        if image:
            contents.insert(0, image_part(image))
        deadline = min(self.deadline_seconds, deadline_seconds or self.deadline_seconds)
        start = time.monotonic()
        per_attempt = min(self.per_model_seconds, max(MIN_ATTEMPT_SECONDS, deadline * ATTEMPT_SHARE))
        tried: list[str] = []
        for model in self.models:
            if _skip_until.get(model, 0) > time.monotonic():
                continue
            left = deadline - (time.monotonic() - start)
            if left < MIN_ATTEMPT_SECONDS:
                tried.append("(시간 초과로 중단)")
                break
            try:
                text = await asyncio.wait_for(
                    self._call(model, contents, temperature), timeout=min(left, per_attempt)
                )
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
            log.warning("Gemini %s 실패, 다음 모델로", tried[-1])
        msg = f"모든 Gemini 모델이 실패했어요: {', '.join(tried) or '시도할 모델 없음'}"
        log.warning(msg)
        raise LLMError(msg)


_DATA_URL = re.compile(r"^data:(image/[a-zA-Z0-9.+-]+);base64,(.+)$", re.S)


def image_part(data_url: str) -> types.Part:
    """"data:image/...;base64,..." 를 Gemini에 넘길 Part로. 형식이 틀리면 LLMError."""
    m = _DATA_URL.match(data_url.strip())
    if not m:
        raise LLMError("사진은 data:image/...;base64, 형식이어야 해요")
    try:
        data = base64.b64decode(m.group(2), validate=True)
    except (binascii.Error, ValueError) as e:
        raise LLMError("사진 base64가 올바르지 않아요") from e
    return types.Part.from_bytes(data=data, mime_type=m.group(1))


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
