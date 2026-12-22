"""배포용 실행: python -m app

PORT 환경변수(Railway가 정해 줌)로 띄우고, 프록시 뒤에서도 실제 접속 IP를 알 수 있게
X-Forwarded-For 헤더를 믿는다 (요청 횟수 제한이 IP 기준이라서).
"""

import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8000")),
        proxy_headers=True,
        forwarded_allow_ips="*",
    )
