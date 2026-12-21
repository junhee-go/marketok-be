from functools import lru_cache
from pathlib import Path

import yaml

from .models import (
    ChannelScore,
    ChannelScoreRequest,
    Condition,
    ScoreItem,
    ScoringRules,
)

RULES_FILE = Path(__file__).with_name("rules.yml")


@lru_cache
def load_rules(path: Path = RULES_FILE) -> ScoringRules:
    return ScoringRules.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def _any_of(wanted: list[str] | None, given: list[str]) -> bool:
    """조건이 비어 있으면 통과, 아니면 하나라도 겹쳐야 통과."""
    return not wanted or any(g in wanted for g in given)


def _matches(c: Condition, req: ChannelScoreRequest) -> bool:
    return (
        _any_of(c.biz_types, [req.biz_type])
        and _any_of(c.ages, req.ages)
        and _any_of(c.why, req.why)
        and (c.showroom is None or c.showroom == req.showroom)
    )


def score_channels(req: ChannelScoreRequest, rules: ScoringRules | None = None) -> list[ChannelScore]:
    """점수 높은 순. 같은 점수면 rules.yml 순서를 유지한다(FE와 같음)."""
    rules = rules or load_rules()
    short = rules.biz_short_names.get(req.biz_type, req.biz_type)
    result = []
    for ch in rules.channels:
        breakdown = [ScoreItem(label="기본 점수", points=ch.base)]
        reason = None
        for rule in ch.rules:
            if _matches(rule.when, req):
                breakdown.append(ScoreItem(label=rule.label, points=rule.points))
                reason = reason or rule.reason
        total = sum(b.points for b in breakdown)
        why = (reason or ch.reason).replace("{ages}", "·".join(req.ages)).replace("{bizShort}", short)
        result.append(
            ChannelScore(
                id=ch.id,
                name=ch.name,
                icon=ch.icon,
                score=min(max(total, rules.min_score), rules.max_score),
                why=why,
                breakdown=breakdown,
            )
        )
    result.sort(key=lambda s: s.score, reverse=True)  # 안정 정렬
    return result
