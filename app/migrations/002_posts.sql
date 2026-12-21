-- 생성한 게시물 기록.
-- 자주 조회할 값은 컬럼으로 두고, 나머지는 meta(JSON)에 그대로 담는다.
-- 새 값이 필요해지면 우선 meta에 쌓이고, 자주 쓰게 되면 새 마이그레이션에서 컬럼으로 뺀다.
CREATE TABLE posts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    biz_type     TEXT,
    store_name   TEXT,
    channels     TEXT,                       -- JSON 배열 ["insta","place"]
    content_type TEXT,
    tone         TEXT,
    hook         TEXT,
    caption      TEXT,
    result       TEXT NOT NULL,              -- 모델이 돌려준 JSON 전체
    meta         TEXT NOT NULL DEFAULT '{}', -- FE가 보낸 부가 정보 전체
    prompt       TEXT NOT NULL,
    provider     TEXT NOT NULL,
    model        TEXT NOT NULL
);

CREATE INDEX posts_created_at ON posts (created_at);
