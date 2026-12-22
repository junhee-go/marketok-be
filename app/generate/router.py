import sqlite3
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException

from ..ratelimit import limit_ai, limit_api
from ..db import get_db
from ..llm import LLMClient, LLMError, get_llm
from ..posts import repo
from .models import GenerateRequest, GenerateResponse

router = APIRouter(prefix="/api", tags=["generate"], dependencies=[Depends(limit_api)])


def _shape_ok(kind: str, r: dict[str, Any]) -> bool:
    """FE가 받아들이는 최소 모양인지. 아니면 FE가 템플릿으로 대신하도록 502를 준다."""
    if kind == "post":  # 카드뉴스 {hook, caption} 또는 블로그 {title, sections}
        card = isinstance(r.get("hook"), str) and isinstance(r.get("caption"), str)
        blog = isinstance(r.get("title"), str) and isinstance(r.get("sections"), list) and bool(r["sections"])
        return card or blog
    if kind == "report":
        return isinstance(r.get("headline"), str) and isinstance(r.get("items"), list) and bool(r["items"])
    return isinstance(r.get("ui"), dict)


NEED = {"post": "hook·caption 또는 title·sections", "report": "headline·items", "chat": "ui 객체"}
TEMPERATURE = {"chat": 0.5, "post": 0.7, "report": 0.7}


@router.post(
    "/generate",
    response_model=GenerateResponse,
    responses={
        502: {"description": "모델 호출 실패·시간 초과·모양이 틀린 응답. FE는 템플릿으로 대신한다"},
        503: {"description": "AI 키가 설정되지 않음. FE는 템플릿으로 대신한다"},
        429: {"description": "요청 횟수 제한 초과. FE는 템플릿으로 대신한다"},
    },
    dependencies=[Depends(limit_ai)],
)
async def generate(
    req: GenerateRequest,
    llm: Annotated[LLMClient | None, Depends(get_llm)],
    db: Annotated[sqlite3.Connection, Depends(get_db)],
) -> GenerateResponse:
    """FE가 만든 프롬프트로 AI를 부르고 JSON 결과를 돌려준다. kind=post면 게시물 기록에 저장한다.

    FE aiJSON(prompt, kind, meta, image)를 대신하는 API. 실패하면 4xx/5xx를 주고, FE는 지금처럼 템플릿 문구로 대신한다.
    """
    if llm is None:
        raise HTTPException(503, "AI 키가 설정되지 않았어요 (.env의 GEMINI_API_KEY)")
    try:
        out = await llm.generate_json(req.prompt, image=req.image, temperature=TEMPERATURE[req.kind])
    except LLMError as e:
        raise HTTPException(502, str(e)) from e
    if not _shape_ok(req.kind, out.data):
        raise HTTPException(502, f"모델 응답에 {NEED[req.kind]}이 없어요")

    post_id = None
    if req.kind == "post":
        post_id = repo.insert_post(
            db, meta=req.meta, result=out.data, prompt=req.prompt, provider=llm.provider, model=out.model
        )
    return GenerateResponse(result=out.data, provider=llm.provider, model=out.model, post_id=post_id)
