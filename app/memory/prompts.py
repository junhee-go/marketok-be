"""memory/extract, memory/next-question 에서 쓰는 프롬프트. 항목 이름은 fields.yml (FE MEM_META와 같음)."""

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from .models import Fact

FIELDS_FILE = Path(__file__).with_name("fields.yml")

BIZ_LABELS = {
    "cafe": "카페·베이커리",
    "food": "음식점",
    "beauty": "뷰티·헤어",
    "maker": "제조·공방",
    "shop": "온라인 쇼핑몰",
    "edu": "학원·교육",
}


@lru_cache
def biz_meta() -> dict[str, Any]:
    return yaml.safe_load(FIELDS_FILE.read_text(encoding="utf-8"))


def fields_for(biz_type: str) -> list[dict[str, str]]:
    meta = biz_meta()
    return (meta.get(biz_type) or meta["cafe"])["fields"]


def _store_line(biz_type: str, store_name: str) -> str:
    return f"업종: {BIZ_LABELS.get(biz_type, biz_type)} / 가게 이름: {store_name or '(미정)'}"


def extract_prompt(biz_type: str, store_name: str, text: str) -> str:
    fields = fields_for(biz_type)
    lines = "\n".join(
        f'- {f["key"]}: {f["label"]}' + (f' (형식 예: {f["example"]})' if f.get("example") else "") for f in fields
    )
    shape = ", ".join(f'"{f["key"]}":""' for f in fields)
    return f"""너는 작은 가게 사장님이 쓴 소개글에서 마케팅에 쓸 가게 정보를 뽑아 정리하는 도우미야.
{_store_line(biz_type, store_name)}

아래 소개글에서 다음 항목을 찾아 형식 예처럼 짧은 명사구로 정리해 (각 60자 이내, "~입니다" 같은 문장으로 쓰지 않는다).
{lines}

규칙: 소개글에 없는 내용은 지어내지 말고 빈 문자열로 둔다. 가격·시간·숫자는 소개글에 쓰인 그대로 옮긴다. 한 내용을 여러 항목에 겹쳐 쓰지 않는다. 이모지 금지.

소개글:
\"\"\"
{text}
\"\"\"

JSON 하나만 출력: {{{shape}}}"""


def next_question_prompt(biz_type: str, store_name: str, profile: dict[str, str], facts: list[Fact]) -> str:
    fields = fields_for(biz_type)
    known = [f'- {f["label"]}: {profile[f["key"]]}' for f in fields if profile.get(f["key"], "").strip()]
    known += [f"- {x.label}: {x.value}" for x in facts]
    empty = [f["label"] for f in fields if not profile.get(f["key"], "").strip()]
    examples = "\n".join(f"- {q}" for q in (biz_meta().get(biz_type) or biz_meta()["cafe"]).get("questions", []))
    return f"""너는 모바일 앱 '마케톡'의 마케팅 에이전트 '뿌뿌'야. 사장님께 가게에 대해 질문을 딱 하나 해서, 다음 SNS 게시물에 쓸 이야기를 모은다.
{_store_line(biz_type, store_name)}

이미 아는 정보:
{chr(10).join(known) if known else '- (아직 없음)'}

아직 비어 있는 항목: {', '.join(empty) if empty else '(없음)'}

질문 예시 (그대로 베끼지 말고 참고만):
{examples}

규칙:
- 이미 아는 내용은 다시 묻지 않는다.
- 손님이 "가보고 싶다"고 느낄 이야기(재료, 만드는 과정, 손님 반응, 특별한 순간, 사장님의 고집)를 끌어내는 질문.
- 해요체, 40자 이내, 질문 하나만.
- 사장님이 탭 한 번으로 고를 수 있는 보기 4개 (각 15자 이내, 서로 겹치지 않게).
- key: 영어 소문자 snake_case 한 단어 (예: best_time), label: 답을 기억할 때 붙일 짧은 이름 (10자 이내).
- 이모지 금지.

JSON 하나만 출력: {{"question":"","chips":["","","",""],"key":"","label":""}}"""


def clean_profile(raw: dict[str, Any], biz_type: str) -> dict[str, str]:
    """모델 응답에서 이 업종의 항목만 문자열로 남긴다."""
    return {
        f["key"]: str(raw.get(f["key"]) or "").strip()[:200]
        for f in fields_for(biz_type)
        if isinstance(raw.get(f["key"]), (str, int, float))
    }


def clean_question(raw: dict[str, Any]) -> dict[str, Any] | None:
    q = raw.get("question")
    if not isinstance(q, str) or not q.strip():
        return None
    chips = raw.get("chips") or raw.get("options") or []
    chips = [str(c).strip()[:30] for c in chips if isinstance(c, (str, int, float)) and str(c).strip()] if isinstance(chips, list) else []
    key = re.sub(r"[^a-z0-9_]", "", str(raw.get("key") or "").lower())[:40] or "fact"
    label = str(raw.get("label") or "").strip()[:30]
    return {"question": q.strip()[:120], "chips": list(dict.fromkeys(chips))[:4], "key": key, "label": label}
