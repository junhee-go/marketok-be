import json
from functools import lru_cache
from typing import Any

from google import genai
from google.genai import types

from . import LLMError


@lru_cache
def _client(api_key: str, timeout_ms: int) -> genai.Client:
    return genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=timeout_ms))


class GeminiClient:
    provider = "gemini"

    def __init__(self, api_key: str, model: str, timeout_seconds: float = 30.0):
        self.model = model
        self._client = _client(api_key, int(timeout_seconds * 1000))

    async def generate_json(self, prompt: str) -> dict[str, Any]:
        try:
            res = await self._client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
        except Exception as e:  # SDK·네트워크·시간 초과 오류를 한 가지로 묶는다
            raise LLMError(f"Gemini 호출 실패: {type(e).__name__}: {e}") from e
        return parse_json_object(res.text)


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
