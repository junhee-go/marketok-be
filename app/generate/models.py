from typing import Any, Literal

from pydantic import ConfigDict, Field

from ..channels.models import CamelModel


class PostMeta(CamelModel):
    """게시물 생성 때 FE가 같이 보내는 정보. 여기 없는 필드도 받아서 posts.meta에 그대로 저장한다."""

    model_config = ConfigDict(extra="allow")

    biz_type: str | None = None
    store_name: str | None = None
    channels: list[str] | None = None
    content_type: str | None = None
    tone: str | None = None


class GenerateRequest(CamelModel):
    kind: Literal["post", "chat"] = Field(
        description="post: 게시물 문구(FE genPost), chat: 자유 질문 답변(FE userSays)",
    )
    prompt: str = Field(min_length=1, max_length=12000, description="FE가 만든 프롬프트 그대로")
    meta: PostMeta = Field(default_factory=PostMeta, description="kind=post일 때 게시물 기록에 남길 정보")


class GenerateResponse(CamelModel):
    result: dict[str, Any] = Field(description="모델이 돌려준 JSON. FE aiJSON()의 반환값과 같다")
    provider: str
    model: str = Field(description="실제로 응답한 모델")
    post_id: int | None = Field(None, description="kind=post면 저장된 게시물 id")
