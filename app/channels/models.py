from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

BizType = Literal["cafe", "food", "beauty", "maker", "shop", "edu"]
Age = Literal["10대", "20대", "30대", "40대", "50대 이상"]
Why = Literal["맛·품질", "가격", "분위기·사진", "가까워서", "사장님 친절"]


class CamelModel(BaseModel):
    """JSON 필드는 FE와 같은 camelCase(bizType)로 주고받는다."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class ChannelScoreRequest(CamelModel):
    biz_type: BizType
    ages: list[Age] = Field(default_factory=list, max_length=5)
    why: list[Why] = Field(default_factory=list, max_length=5)
    showroom: bool = Field(False, description="손님이 찾아올 수 있는 매장·쇼룸이 있는지")


class ScoreItem(CamelModel):
    label: str
    points: int


class ChannelScore(CamelModel):
    """FE ScoreList 아이템 모양(id, name, icon, score, why) + 점수 근거(breakdown).

    score는 min~max로 자른 값이라 breakdown 합과 다를 수 있다.
    """

    id: str
    name: str
    icon: str
    score: int
    why: str
    breakdown: list[ScoreItem]


class ChannelScoreResponse(CamelModel):
    channels: list[ChannelScore]


# ── rules.yml 구조 ──


class Condition(BaseModel):
    """지정한 항목은 모두 맞아야 하고(AND), 항목 안의 값은 하나만 맞으면 된다(OR)."""

    biz_types: list[str] | None = None
    ages: list[str] | None = None
    why: list[str] | None = None
    showroom: bool | None = None


class Rule(BaseModel):
    label: str
    points: int
    when: Condition = Condition()
    reason: str | None = None


class Channel(BaseModel):
    id: str
    name: str
    icon: str
    base: int
    reason: str
    rules: list[Rule] = []


class ScoringRules(BaseModel):
    min_score: int
    max_score: int
    biz_short_names: dict[str, str] = {}
    channels: list[Channel]
