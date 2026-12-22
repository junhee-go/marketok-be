from typing import Any

from pydantic import Field, field_validator, model_validator

from ..channels.models import BizType, CamelModel

Text = Field(default="", max_length=500)


class Fact(CamelModel):
    """대화로 배운 사실 하나. FE의 예전 모양({q, a} 나 문자열)도 받아준다."""

    key: str | None = Field(None, max_length=60)
    label: str = Field("가게 특징", max_length=100)
    value: str = Field(min_length=1, max_length=500)
    source: str | None = Field(None, max_length=30)

    @model_validator(mode="before")
    @classmethod
    def legacy(cls, v: Any):
        if isinstance(v, str):
            return {"label": "가게 특징", "value": v}
        if isinstance(v, dict) and "value" not in v and "a" in v:
            return {**v, "value": v.get("a"), "label": v.get("label") or v.get("q") or "가게 특징"}
        return v

    @field_validator("label", "value", mode="before")
    @classmethod
    def strip(cls, v):
        return str(v).strip() if v is not None else v


class Memory(CamelModel):
    profile: dict[str, str] = Field(default_factory=dict)
    facts: list[Fact] = Field(default_factory=list)
    prefs: dict[str, Any] = Field(default_factory=dict)


class MemoryResponse(CamelModel):
    ok: bool = True
    found: bool = Field(description="DB에 이 가게 기억이 있었는지")
    mem: Memory


class StoreRef(CamelModel):
    store_key: str = Field(min_length=1, max_length=200, description='"업종:가게이름"')
    biz_type: BizType = "cafe"
    store_name: str = Field("", max_length=100)


class MemorySaveRequest(StoreRef):
    """FE의 syncMem(). 보낸 내용으로 가게 기억 전체를 바꾼다 (지운 사실도 반영되도록)."""

    profile: dict[str, str] = Field(default_factory=dict)
    facts: list[Fact] = Field(default_factory=list, max_length=200)
    prefs: dict[str, Any] = Field(default_factory=dict)

    @field_validator("profile", mode="before")
    @classmethod
    def profile_strings(cls, v):
        if not isinstance(v, dict):
            return {}
        return {str(k)[:40]: str(val or "").strip()[:500] for k, val in list(v.items())[:20]}


class FactAddRequest(StoreRef):
    key: str | None = Field(None, max_length=60)
    label: str = Field("가게 특징", max_length=100)
    value: str = Field(min_length=1, max_length=500)
    source: str | None = Field(None, max_length=30)


class ExtractRequest(CamelModel):
    biz_type: BizType = "cafe"
    store_name: str = Field("", max_length=100)
    text: str = Field(min_length=1, max_length=3000, description="사장님이 붙여넣은 가게 소개글")


class ExtractResponse(CamelModel):
    ok: bool = True
    profile: dict[str, str]
    model: str


class NextQuestionRequest(CamelModel):
    biz_type: BizType = "cafe"
    store_name: str = Field("", max_length=100)
    profile: dict[str, str] = Field(default_factory=dict)
    facts: list[Fact] = Field(default_factory=list, max_length=200)

    @field_validator("profile", mode="before")
    @classmethod
    def profile_strings(cls, v):
        return MemorySaveRequest.profile_strings(v)


class NextQuestionResponse(CamelModel):
    ok: bool = True
    question: str
    chips: list[str]
    key: str
    label: str
    model: str
