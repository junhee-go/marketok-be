from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    cors_allowed_origins: Annotated[list[str], NoDecode] = [
        "http://localhost:5178",
        "http://127.0.0.1:5178",
    ]
    db_path: Path = Path("data/marketok.db")

    gemini_api_key: str = ""
    # 앞에서부터 시도하고, 막히면(503·429·404 등) 다음 모델로 넘어간다. 좋은 모델을 앞에 둔다.
    # 무료 등급에서 실제로 잘 받아진 순서 (2026-12 측정: 3.5-flash-lite가 가장 안정적)
    gemini_models: Annotated[list[str], NoDecode] = [
        "gemini-3.5-flash-lite",
        "gemini-flash-lite-latest",
        "gemini-3.8-flash",
        "gemini-4-helium",
        "gemini-3.5-flash",
        "gemini-3.1-flash-lite",
    ]
    # 모든 모델 시도를 합친 최대 시간(초). FE는 30초가 지나면 템플릿으로 넘어가므로 그보다 짧게.
    llm_timeout_seconds: float = 25.0
    # 모델 하나를 기다리는 최대 시간(초)
    llm_per_model_seconds: float = 12.0

    # IP 하나가 1분에 보낼 수 있는 요청 수 (0이면 제한 없음)
    ai_rate_limit_per_minute: int = 10
    api_rate_limit_per_minute: int = 120

    @field_validator("cors_allowed_origins", "gemini_models", mode="before")
    @classmethod
    def split_origins(cls, v):
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @property
    def db_file(self) -> Path:
        return self.db_path if self.db_path.is_absolute() else ROOT / self.db_path


@lru_cache
def get_settings() -> Settings:
    return Settings()
