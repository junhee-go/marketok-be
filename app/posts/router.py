import sqlite3
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query

from ..ratelimit import limit_api
from ..db import get_db
from . import repo

router = APIRouter(prefix="/api/posts", tags=["posts"], dependencies=[Depends(limit_api)])

Db = Annotated[sqlite3.Connection, Depends(get_db)]


@router.get("")
def list_posts(
    db: Db,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[dict[str, Any]]:
    """생성한 게시물 목록 (최신순, 요약)."""
    return repo.list_posts(db, limit, offset)


@router.get("/{post_id}")
def get_post(post_id: int, db: Db) -> dict[str, Any]:
    """게시물 하나 (모델 응답 전체, 메타, 프롬프트 포함)."""
    post = repo.get_post(db, post_id)
    if post is None:
        raise HTTPException(404, "게시물을 찾을 수 없어요")
    return post
