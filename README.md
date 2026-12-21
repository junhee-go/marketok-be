# marketok-be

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
| POST | `/api/channels` | ✅ | 가게 정보·손님 답변 → 채널별 추천 점수, 이유, 점수 근거 |
| POST | `/api/generate` | 예정 | Claude API로 게시물 문구·A2UI 응답 생성 |

## 채널 추천 점수 (`/api/channels`)

규칙은 코드가 아니라 [`app/channels/rules.yml`](app/channels/rules.yml)에 있어요. 점수를 바꾸려면 이 파일만 고치면 돼요.

- 점수 = 기본 점수 + 조건이 맞는 규칙의 점수 합, 마지막에 28~96점으로 잘라요.
- 응답 모양은 FE `ScoreList` 아이템(`id, name, icon, score, why`)과 같고, 점수 근거 `breakdown`이 더 붙어요.
- `showroom`을 안 보내면 FE의 `scoreChannels()`와 점수·순서·문구가 똑같아요. FE 함수를 실제로 돌려 만든 360가지 경우로 테스트해요(`tests/fixtures/fe-parity-cases.json`).
- FE에 없던 규칙: 제조·공방, 쇼핑몰이 `showroom: true`면 네이버 플레이스 +24, 당근 +10.

요청 예시:

```json
POST /api/channels
{"bizType": "maker", "ages": ["40대", "50대 이상"], "why": ["맛·품질"], "showroom": true}
```

응답 (앞부분):

```json
{"channels": [
  {"id": "blog", "name": "네이버 블로그", "icon": "pen", "score": 78,
   "why": "꼼꼼히 비교하는 손님이 검색으로 찾아와요",
   "breakdown": [{"label": "기본 점수", "points": 44},
                 {"label": "비교해 보고 고르는 업종", "points": 20},
                 {"label": "40대 이상 손님", "points": 14}]},
  {"id": "place", "name": "네이버 플레이스", "icon": "pin", "score": 76, "...": "..."}
]}
```

## 설정 (.env)

| 이름 | 기본값 | 설명 |
| --- | --- | --- |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5178,http://127.0.0.1:5178` | API를 부를 수 있는 FE 주소 |
| `DB_PATH` | `data/marketok.db` | SQLite 파일 위치 |
| `ANTHROPIC_API_KEY` | (없음) | Claude API 키. 절대 커밋하지 않기 |
