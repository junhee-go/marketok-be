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
    gemini_model: str = "gemini-2.5-flash"
    llm_timeout_seconds: float = 30.0

    @field_validator("cors_allowed_origins", mode="before")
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
