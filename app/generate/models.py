from typing import Any, Literal

from pydantic import ConfigDict, Field

from ..channels.models import CamelModel

# 사진은 data URL로 받는다. 약 7MB 사진까지 (base64는 원본보다 1/3 크다)
MAX_IMAGE_CHARS = 10_000_000


class PostMeta(CamelModel):
    """게시물 생성 때 FE가 같이 보내는 정보. 여기 없는 필드도 받아서 posts.meta에 그대로 저장한다.

    FE 버전에 따라 평평한 모양(bizType, storeName…)이나 묶인 모양(biz: {type, name}, post: {type, tone})으로 온다.
    """

    model_config = ConfigDict(extra="allow")

    store_key: str | None = None
    biz_type: str | None = None
    store_name: str | None = None
    channels: list[str] | None = None
    content_type: str | None = None
    tone: str | None = None
    biz: dict[str, Any] | None = None
    post: dict[str, Any] | None = None

    def _pick(self, flat: str | None, group: dict[str, Any] | None, key: str) -> str | None:
        if flat:
            return flat
        v = (group or {}).get(key)
        return str(v) if isinstance(v, (str, int, float)) and str(v) else None

    @property
    def biz_type_value(self) -> str | None:
        return self._pick(self.biz_type, self.biz, "type")

    @property
    def store_name_value(self) -> str | None:
        return self._pick(self.store_name, self.biz, "name")

    @property
    def content_type_value(self) -> str | None:
        return self._pick(self.content_type, self.post, "type")

    @property
    def tone_value(self) -> str | None:
        return self._pick(self.tone, self.post, "tone")


class GenerateRequest(CamelModel):
    kind: Literal["post", "chat", "report"] = Field(
        description="post: 게시물(카드뉴스·블로그), chat: 자유 질문 답변, report: 성과 분석 보고서",
    )
    prompt: str = Field(min_length=1, max_length=20000, description="FE가 만든 프롬프트 그대로")
    meta: PostMeta = Field(default_factory=PostMeta, description="kind=post일 때 게시물 기록에 남길 정보")
    image: str | None = Field(
        None,
        max_length=MAX_IMAGE_CHARS,
        pattern=r"^data:image/[a-zA-Z0-9.+-]+;base64,",
        description="함께 보낼 사진 (data:image/...;base64,...). DB에는 저장하지 않는다",
    )


class GenerateResponse(CamelModel):
    ok: bool = True
    result: dict[str, Any] = Field(description="모델이 돌려준 JSON. FE aiJSON()의 반환값과 같다")
    provider: str
    model: str = Field(description="실제로 응답한 모델")
    post_id: int | None = Field(None, description="kind=post면 저장된 게시물 id")
