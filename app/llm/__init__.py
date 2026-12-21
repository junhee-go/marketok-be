"""AI 모델 호출. 다른 회사 모델로 바꾸려면 LLMClient를 구현한 클래스를 하나 더 만들고 get_llm()만 고친다."""

from typing import Any, Protocol

from ..config import get_settings


class LLMError(Exception):
    """모델 호출 실패, 시간 초과, JSON이 아닌 응답 등."""


class LLMClient(Protocol):
    provider: str
    model: str

    async def generate_json(self, prompt: str) -> dict[str, Any]:
        """프롬프트를 보내고 모델이 돌려준 JSON 객체를 돌려준다. 실패하면 LLMError."""
        ...


def get_llm() -> LLMClient | None:
    """FastAPI 의존성. API 키가 없으면 None."""
    s = get_settings()
    if not s.gemini_api_key:
        return None
    from .gemini import GeminiClient

    return GeminiClient(api_key=s.gemini_api_key, model=s.gemini_model, timeout_seconds=s.llm_timeout_seconds)
