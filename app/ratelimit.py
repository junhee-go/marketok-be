"""IP별 요청 횟수 제한 (메모리, 1분 창).

공개 주소로 배포하면 누구나 AI API를 부를 수 있어서, Gemini 무료 한도(모델당 하루 20번)를
남이 다 써 버리지 않게 막는다. 서버를 다시 켜면 기록은 사라진다. 서버 한 대 기준.
"""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from .config import get_settings

WINDOW = 60.0
_hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _check(bucket: str, limit: int, request: Request) -> None:
    if limit <= 0:  # 0이면 제한 없음
        return
    now = time.monotonic()
    q = _hits[(bucket, _client_ip(request))]
    while q and now - q[0] > WINDOW:
        q.popleft()
    if len(q) >= limit:
        retry = int(WINDOW - (now - q[0])) + 1
        raise HTTPException(
            429, f"요청이 너무 많아요. {retry}초 뒤에 다시 시도해 주세요", headers={"Retry-After": str(retry)}
        )
    q.append(now)


def limit_ai(request: Request) -> None:
    """Gemini를 부르는 API용 (generate, memory/extract, memory/next-question)."""
    _check("ai", get_settings().ai_rate_limit_per_minute, request)


def limit_api(request: Request) -> None:
    """나머지 API용."""
    _check("api", get_settings().api_rate_limit_per_minute, request)


def reset() -> None:
    _hits.clear()
