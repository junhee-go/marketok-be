"""AI 모델 호출. 다른 회사 모델로 바꾸려면 LLMClient를 구현한 클래스를 하나 더 만들고 get_llm()만 고친다."""

from dataclasses import dataclass
from typing import Any, Protocol

from ..config import get_settings


class LLMError(Exception):
    """모델 호출 실패, 시간 초과, JSON이 아닌 응답 등."""


@dataclass
class LLMResult:
    data: dict[str, Any]
    model: str  # 실제로 응답한 모델


class LLMClient(Protocol):
    provider: str

    async def generate_json(
        self,
        prompt: str,
        *,
        image: str | None = None,
        temperature: float | None = None,
        deadline_seconds: float | None = None,
    ) -> LLMResult:
        """프롬프트를 보내고 모델이 돌려준 JSON 객체를 돌려준다. 실패하면 LLMError.

        image: "data:image/jpeg;base64,..." 형식의 사진 (선택)
        deadline_seconds: 이번 호출만 전체 제한 시간을 줄일 때 (FE가 더 빨리 포기하는 API용)
        """
        ...


def get_llm() -> LLMClient | None:
    """FastAPI 의존성. API 키가 없으면 None."""
    s = get_settings()
    if not s.gemini_api_key:
        return None
    from .gemini import GeminiClient

    return GeminiClient(
        api_key=s.gemini_api_key,
        models=s.gemini_models,
        deadline_seconds=s.llm_timeout_seconds,
        per_model_seconds=s.llm_per_model_seconds,
    )
