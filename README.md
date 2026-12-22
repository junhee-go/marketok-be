# marketok-be

[마케톡](https://github.com/thighburger/marketok) 백엔드 API 서버예요.

- 스택: Python, FastAPI, SQLite
- 배포: Railway (아래 [Railway 배포](#railway-배포)). 로컬 개발은 노트북에서 FE·BE를 함께 띄워요.

```
브라우저 ─▶ FE  (Railway, 팀원 FE + Node 서버)
   └──────▶ BE  (Railway, 이 저장소) ─▶ /data/marketok.db (SQLite, Railway 볼륨)
                                     └▶ Gemini API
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

## 요청 횟수 제한

공개 주소에서는 누구나 API를 부를 수 있어서, Gemini 무료 한도(모델당 하루 20번)를 남이 다 써 버리지 않게 IP별로 1분 횟수를 제한해요. 넘으면 429와 `Retry-After`를 주고, FE는 템플릿으로 대신해요. 기록은 메모리에만 있어서 서버를 다시 켜면 초기화돼요.

## 시연 전 체크

1. 리허설 데이터 지우기: 로컬은 `.venv\Scripts\python scripts\reset_db.py`, Railway는 볼륨의 `/data/marketok.db`를 지우고 재배포
2. **리허설은 시연 전날에** (Gemini 무료 한도는 모델당 하루 20번, 한국 시간 오후 5시쯤 초기화)
3. `/api/health`와 FE 화면의 "AI 연결됨" 확인

## 테스트

```powershell
.venv\Scripts\python -m pytest
```

## API

| 메서드 | 경로 | 상태 | 설명 |
| --- | --- | --- | --- |
| GET | `/api/health` | ✅ | 서버 상태 확인 |
| POST | `/api/channels` | ✅ | 가게 정보·손님 답변 → 채널별 추천 점수, 이유, 점수 근거 |
| POST | `/api/generate` | ✅ | Gemini로 게시물 문구·A2UI 응답 생성, 게시물은 DB에 기록 |
| GET | `/api/posts` | ✅ | 생성한 게시물 목록 (최신순, `limit`·`offset`) |
| GET | `/api/posts/{id}` | ✅ | 게시물 하나 (모델 응답 전체·메타·프롬프트) |
| GET | `/api/memory?storeKey=` | ✅ | 가게 기억 불러오기 |
| POST | `/api/memory` | ✅ | 가게 기억 저장 (통째로 바꿈) |
| POST | `/api/memory/fact` | ✅ | 사실 하나 기억 |
| POST | `/api/memory/extract` | ✅ | 사장님 소개글 → 가게 정보 4칸 (AI) |
| POST | `/api/memory/next-question` | ✅ | 다음에 물어볼 질문과 보기 (AI) |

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

## AI 생성 (`/api/generate`)

FE의 `aiJSON(prompt)`를 대신하는 API예요. 프롬프트는 지금처럼 FE가 만들고, BE는 Gemini를 불러 JSON을 돌려줘요.
API 키는 BE의 `.env`에만 있어서 브라우저에 드러나지 않아요.

```json
POST /api/generate
{"kind": "post", "prompt": "<FE가 만든 프롬프트>",
 "meta": {"bizType": "cafe", "storeName": "달빛베이커리", "channels": ["insta"], "contentType": "behind", "tone": "다정하게"}}

→ 200 {"result": {"slides": [...], "hook": "...", "caption": "...", "tags": [...], "shots": [...]},
       "provider": "gemini", "model": "gemini-3.5-flash-lite", "postId": 1}
```

- `kind`: `post`(게시물: 카드뉴스 또는 블로그), `chat`(자유 질문 답변), `report`(성과 분석 보고서)
- `image`: 함께 보낼 사진 (`data:image/...;base64,...`, 선택). 모델에는 보내지만 DB에는 저장하지 않아요.
- `result`는 모델이 준 JSON 그대로예요. FE가 지금 `aiJSON()`에서 받는 값과 같아요.
- 성공 조건: `post`는 `hook`·`caption`(카드뉴스) 또는 `title`·`sections`(블로그), `report`는 `headline`·`items`, `chat`은 `ui`. 없으면 502를 줘요.
- 실패하면 FE는 지금처럼 템플릿 문구로 대신해요. 키 없음 503, 모델 실패·시간 초과·모양 틀림 502.
- `kind=post`가 성공하면 `posts` 테이블에 기록돼요. `meta`는 평평한 모양(`bizType`, `storeName`…)이나 묶인 모양(`biz:{type,name}`, `post:{type,tone}`) 둘 다 받고, 정해지지 않은 필드도 그대로 저장돼요.
- 모델은 순서대로 시도해요. 무료 등급은 "사용량 많음(503)"이 잦고 모델당 하루 요청 한도(20번)가 있어서, 한 모델이 막혀도 다른 모델로 답할 수 있게 했어요. 서비스가 끝난 모델(404)은 서버를 다시 켤 때까지, 한도를 넘은 모델(429)은 1분 동안 건너뛰어요.
- `model`에는 실제로 답한 모델이 들어가요.
- 다른 회사 모델로 바꾸려면 `app/llm/`에 클래스를 하나 추가하고 `get_llm()`만 고치면 돼요.

## 가게 기억 (`/api/memory`)

FE의 "우리 가게 정보"(`S.mem`)를 저장해요. 가게는 FE가 만드는 `storeKey`(`업종:가게이름`, 예: `cafe:달빛베이커리`)로 구분해요.

| 항목 | 내용 | 저장 위치 |
| --- | --- | --- |
| `profile` | 업종별 4칸: `product`, `spec`, `strength`, `pitch` (이름은 [`app/memory/fields.yml`](app/memory/fields.yml)) | `stores.profile` |
| `facts` | 대화로 배운 사실 목록 `[{key, label, value, source}]` | `store_facts` (같은 내용은 한 번만) |
| `prefs` | 자주 고른 말투·형식 횟수 `{tones:{}, fmts:{}}` | `stores.prefs` |

- `POST /api/memory`는 보낸 내용으로 **통째로 바꿔요**. FE에서 사실을 지우면 BE에서도 지워져요.
- `POST /api/memory/fact`는 사실 하나만 더해요. 다른 정보는 건드리지 않아요.
- `extract`·`next-question`은 Gemini를 써요. FE가 각각 12초·10초에 포기해서 BE도 그 안에 끝내요. 실패하면 502/503을 주고, FE는 자체 규칙으로 대신해요.

```json
POST /api/memory/extract
{"bizType": "cafe", "storeName": "달빛베이커리", "text": "망원역 근처 작은 베이커리 카페예요. 매일 오전 9시와 오후 2시에 …"}
→ {"ok": true, "profile": {"product": "소금빵", "spec": "소금빵 3,800원 / 망원역 근처",
     "strength": "매일 오전 9시와 오후 2시 프랑스산 버터로 굽음", "pitch": "조용해서 혼카페나 퇴근길 포장하기 좋은 작은 베이커리 카페"},
   "model": "gemini-3.5-flash-lite"}

POST /api/memory/next-question
{"bizType": "cafe", "storeName": "달빛베이커리", "profile": {"product": "소금빵"}, "facts": []}
→ {"ok": true, "question": "사장님이 가장 자부하는 소금빵의 비결은 무엇인가요?",
   "chips": ["좋은 버터와 밀가루", "당일 갓 구운 신선함", "겉바속촉 굽기 기술", "특별한 반죽 숙성"],
   "key": "secret", "label": "…", "model": "gemini-3.5-flash-lite"}
```

## DB

- `data/marketok.db` (SQLite 파일). 서버가 켜질 때 자동으로 만들어져요.
- 테이블: `posts`(생성한 게시물), `stores`·`store_facts`(가게 기억). 자주 쓰는 값은 컬럼, 나머지는 JSON에 담아요.
- **스키마 바꾸는 법**: `app/migrations/`에 다음 번호 파일을 추가해요 (예: `003_add_views.sql`). 서버가 켜질 때 아직 안 적용된 파일만 실행해서, 기존 데이터는 그대로 남아요. 이미 적용된 파일은 고치지 말고 새 파일을 추가해요.

## Railway 배포

이 저장소에는 Railway 설정(`railway.json`, `Procfile`, `.python-version`)이 들어 있어서, 저장소를 연결하면 바로 떠요.
시작 명령은 `python -m app`이고, Railway가 정해 주는 `PORT`로 떠요. 헬스 체크 경로는 `/api/health`예요.

### 1. 서비스 만들기
1. Railway 프로젝트에서 **New → GitHub Repo → `junhee-go/marketok-be`**
   (비공개 저장소라 저장소 주인이 Railway GitHub 앱에 접근을 허용해야 할 수 있어요)
2. 서비스 Settings → Networking → **Generate Domain** 으로 공개 주소를 만들어요 (예: `https://marketok-be-production.up.railway.app`)

### 2. 볼륨 (꼭 필요)
Railway는 배포할 때마다 서버를 새로 만들어요. **볼륨이 없으면 재배포할 때마다 DB(가게 기억·게시물 기록)가 지워져요.**
- 서비스에 **Volume 추가 → Mount path `/data`**

### 3. 환경변수 (Variables)
| 이름 | 값 | 빠뜨리면 |
| --- | --- | --- |
| `GEMINI_API_KEY` | Gemini API 키 | AI가 항상 실패하고 FE가 템플릿으로만 답해요 |
| `DB_PATH` | `/data/marketok.db` | DB가 볼륨 밖에 생겨서 재배포 때 지워져요 |
| `CORS_ALLOWED_ORIGINS` | FE 주소, 예: `https://market-app.up.railway.app` (여러 개면 쉼표, 끝에 `/` 없이) | **FE가 BE를 부를 때 브라우저가 막아요.** 가장 흔한 실수예요 |

`GEMINI_MODELS`, `AI_RATE_LIMIT_PER_MINUTE` 등은 기본값이면 돼요 (아래 표).

### 4. FE에 BE 주소 알려주기
FE 서비스(팀원 Node 서버)의 Variables에 **`BACKEND_URL` = BE 공개 주소** (끝에 `/` 없이)를 넣고 FE를 재배포해요.
FE가 이 주소로 `/api/generate`, `/api/memory/...`를 불러요.

### 5. 확인
- `https://<BE 주소>/api/health` → `{"status":"ok"}`
- `https://<BE 주소>/docs` → API 문서
- FE를 열고 "우리 가게 정보"를 저장한 뒤 새로고침해도 남아 있으면 BE 연결 성공

## 설정 (.env)

| 이름 | 기본값 | 설명 |
| --- | --- | --- |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5178,http://127.0.0.1:5178` | API를 부를 수 있는 FE 주소 |
| `DB_PATH` | `data/marketok.db` | SQLite 파일 위치 |
| `GEMINI_API_KEY` | (없음) | Gemini API 키 ([발급](https://aistudio.google.com/apikey)). 절대 커밋하지 않기 |
| `GEMINI_MODELS` | `gemini-3.5-flash-lite,…` (코드 기본값) | 쓸 모델 (쉼표로 구분). 앞에서부터 시도하고, 막히면(503·429·404) 다음 모델로 넘어가요 |
| `LLM_TIMEOUT_SECONDS` | `25` | 모든 모델 시도를 합친 최대 시간(초). FE가 30초에 포기해서 그보다 짧게 |
| `LLM_PER_MODEL_SECONDS` | `12` | 모델 하나를 기다리는 최대 시간(초) |
| `AI_RATE_LIMIT_PER_MINUTE` | `10` | IP 하나가 1분에 부를 수 있는 AI API 횟수 (generate, memory/extract, memory/next-question). 0이면 제한 없음 |
| `API_RATE_LIMIT_PER_MINUTE` | `120` | IP 하나가 1분에 부를 수 있는 나머지 API 횟수. 0이면 제한 없음 |
| `PORT` | `8000` | `python -m app`으로 띄울 때 포트 (Railway가 자동으로 정함) |
