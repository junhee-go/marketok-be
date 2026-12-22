from fastapi import APIRouter, Depends

from ..ratelimit import limit_api
from .models import ChannelScoreRequest, ChannelScoreResponse
from .scorer import score_channels

router = APIRouter(prefix="/api", tags=["channels"], dependencies=[Depends(limit_api)])


@router.post("/channels", response_model=ChannelScoreResponse, response_model_by_alias=True)
def channels(req: ChannelScoreRequest) -> ChannelScoreResponse:
    """가게 정보·손님 답변으로 채널별 추천 점수를 매긴다. 규칙은 app/channels/rules.yml."""
    return ChannelScoreResponse(channels=score_channels(req))
