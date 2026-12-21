# marketok-api

[마케톡](https://github.com/thighburger/marketok) 백엔드 API 서버예요.

- 스택: Python, FastAPI, SQLite
- 실행 구조: FE·BE·DB를 모두 노트북 한 대에서 띄우고 localhost로 통신해요. 바깥으로 나가는 건 Claude API 호출뿐이에요.

```
브라우저 ─▶ FE  localhost:5178  (정적 파일 서버)
   └──────▶ BE  localhost:8000  (FastAPI) ─▶ data/marketok.db (SQLite 파일)
                                          └▶ Claude API (인터넷 필요)
```

## 처음 한 번

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
copy .env.example .env      # 필요한 값 채우기
```

FE 저장소는 이 폴더 옆(`..\marketok`)에 클론해 두면 돼요.

## 실행

```powershell
.\start.ps1                 # FE + BE 한 번에
```

- FE: http://localhost:5178
- BE API 문서: http://localhost:8000/docs

BE만 띄우려면 `.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000`

## 시연 전 체크

1. `.venv\Scripts\python scripts\reset_db.py` 로 리허설 데이터 지우기
2. 인터넷 연결 확인 (Claude API용, 폰 핫스팟 준비)
3. 노트북 브라우저로 시연 (다른 기기에서는 노트북의 localhost에 접속할 수 없어요)

## 테스트

```powershell
.venv\Scripts\python -m pytest
```

## API

| 메서드 | 경로 | 상태 | 설명 |
| --- | --- | --- | --- |
| GET | `/api/health` | ✅ | 서버 상태 확인 |
| POST | `/api/channels` | 예정 | 가게 정보·손님 답변 → 채널별 추천 점수, 이유, 점수 근거 |
| POST | `/api/generate` | 예정 | Claude API로 게시물 문구·A2UI 응답 생성 |

## 설정 (.env)

| 이름 | 기본값 | 설명 |
| --- | --- | --- |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5178,http://127.0.0.1:5178` | API를 부를 수 있는 FE 주소 |
| `DB_PATH` | `data/marketok.db` | SQLite 파일 위치 |
| `ANTHROPIC_API_KEY` | (없음) | Claude API 키. 절대 커밋하지 않기 |
