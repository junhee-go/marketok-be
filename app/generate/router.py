import sqlite3
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException

from ..db import get_db
from ..llm import LLMClient, LLMError, get_llm
from ..posts import repo
from .models import GenerateRequest, GenerateResponse

router = APIRouter(prefix="/api", tags=["generate"])


def _check_shape(kind: str, result: dict[str, Any]) -> None:
    """FE가 받아들이는 최소 모양인지 확인한다. 아니면 FE가 템플릿으로 대신하도록 502를 준다."""
    if kind == "post":
        ok = isinstance(result.get("hook"), str) and isinstance(result.get("caption"), str)
    else:
        ok = isinstance(result.get("ui"), dict)
    if not ok:
        need = "hook·caption 문자열" if kind == "post" else "ui 객체"
        raise HTTPException(502, f"모델 응답에 {need}이 없어요")


@router.post(
    "/generate",
    response_model=GenerateResponse,
    responses={
        502: {"description": "모델 호출 실패·시간 초과·모양이 틀린 응답. FE는 템플릿으로 대신한다"},
        503: {"description": "AI 키가 설정되지 않음. FE는 템플릿으로 대신한다"},
    },
)
async def generate(
    req: GenerateRequest,
    llm: Annotated[LLMClient | None, Depends(get_llm)],
    db: Annotated[sqlite3.Connection, Depends(get_db)],
) -> GenerateResponse:
    """FE가 만든 프롬프트로 AI를 부르고 JSON 결과를 돌려준다. kind=post면 게시물 기록에 저장한다.

    FE aiJSON(prompt)를 대신하는 API. 실패하면 4xx/5xx를 주고, FE는 지금처럼 템플릿 문구로 대신한다.
    """
    if llm is None:
        raise HTTPException(503, "AI 키가 설정되지 않았어요 (.env의 GEMINI_API_KEY)")
    try:
        out = await llm.generate_json(req.prompt)
    except LLMError as e:
        raise HTTPException(502, str(e)) from e
    _check_shape(req.kind, out.data)

    post_id = None
    if req.kind == "post":
        post_id = repo.insert_post(
            db, meta=req.meta, result=out.data, prompt=req.prompt, provider=llm.provider, model=out.model
        )
    return GenerateResponse(result=out.data, provider=llm.provider, model=out.model, post_id=post_id)
