import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from ..ratelimit import limit_ai, limit_api
from ..db import get_db
from ..llm import LLMClient, LLMError, get_llm
from . import prompts, repo
from .models import (
    ExtractRequest,
    ExtractResponse,
    Fact,
    FactAddRequest,
    Memory,
    MemoryResponse,
    MemorySaveRequest,
    NextQuestionRequest,
    NextQuestionResponse,
)

router = APIRouter(prefix="/api/memory", tags=["memory"], dependencies=[Depends(limit_api)])

Db = Annotated[sqlite3.Connection, Depends(get_db)]
Llm = Annotated[LLMClient | None, Depends(get_llm)]

AI_ERRORS = {
    502: {"description": "모델 실패·시간 초과·모양이 틀린 응답. FE는 자체 규칙으로 대신한다"},
    503: {"description": "AI 키 없음. FE는 자체 규칙으로 대신한다"},
    429: {"description": "요청 횟수 제한 초과. FE는 자체 규칙으로 대신한다"},
}


@router.get("", response_model=MemoryResponse)
def get_memory(db: Db, store_key: Annotated[str, Query(alias="storeKey", min_length=1, max_length=200)]):
    """가게 기억 불러오기 (FE loadMem). 없으면 빈 기억과 found=false."""
    mem = repo.get_memory(db, store_key)
    return MemoryResponse(found=mem is not None, mem=mem or Memory())


@router.post("", response_model=MemoryResponse)
def save_memory(req: MemorySaveRequest, db: Db):
    """가게 기억 저장 (FE syncMem). 보낸 profile·facts·prefs로 통째로 바꾼다."""
    mem = repo.save_memory(
        db,
        store_key=req.store_key,
        biz_type=req.biz_type,
        store_name=req.store_name,
        profile=req.profile,
        prefs=req.prefs,
        facts=req.facts,
    )
    return MemoryResponse(found=True, mem=mem)


@router.post("/fact", response_model=MemoryResponse)
def add_fact(req: FactAddRequest, db: Db):
    """사실 하나 기억 (FE mem_ans). 같은 내용이 이미 있으면 그대로 둔다."""
    fact = Fact(key=req.key, label=req.label, value=req.value, source=req.source)
    mem = repo.add_fact(db, store_key=req.store_key, biz_type=req.biz_type, store_name=req.store_name, fact=fact)
    return MemoryResponse(found=True, mem=mem)


async def _ai(llm: LLMClient | None, prompt: str, deadline: float, temperature: float):
    if llm is None:
        raise HTTPException(503, "AI 키가 설정되지 않았어요 (.env의 GEMINI_API_KEY)")
    try:
        return await llm.generate_json(prompt, temperature=temperature, deadline_seconds=deadline)
    except LLMError as e:
        raise HTTPException(502, str(e)) from e


@router.post("/extract", response_model=ExtractResponse, responses=AI_ERRORS, dependencies=[Depends(limit_ai)])
async def extract(req: ExtractRequest, llm: Llm):
    """사장님 소개글 → 가게 정보 4칸 (FE '소개글 붙여넣고 자동 채우기'). FE는 12초에 포기한다."""
    out = await _ai(llm, prompts.extract_prompt(req.biz_type, req.store_name, req.text), deadline=11, temperature=0.2)
    profile = prompts.clean_profile(out.data, req.biz_type)
    if not any(profile.values()):
        raise HTTPException(502, "모델이 뽑아낸 가게 정보가 없어요")
    return ExtractResponse(profile=profile, model=out.model)


@router.post("/next-question", response_model=NextQuestionResponse, responses=AI_ERRORS, dependencies=[Depends(limit_ai)])
async def next_question(req: NextQuestionRequest, llm: Llm):
    """아직 모르는 가게 이야기를 끌어낼 다음 질문과 보기 (FE ask_next_q). FE는 10초에 포기한다."""
    out = await _ai(
        llm,
        prompts.next_question_prompt(req.biz_type, req.store_name, req.profile, req.facts),
        deadline=9,
        temperature=0.7,
    )
    q = prompts.clean_question(out.data)
    if q is None:
        raise HTTPException(502, "모델 응답에 질문이 없어요")
    return NextQuestionResponse(**q, model=out.model)
