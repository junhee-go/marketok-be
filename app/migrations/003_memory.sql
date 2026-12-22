-- 가게 기억(memory): FE의 S.mem 과 같은 구조.
--   profile: 업종별 4칸 (product, spec, strength, pitch)  → stores.profile (JSON)
--   prefs:   자주 고른 말투·형식 횟수 {tones:{}, fmts:{}} → stores.prefs (JSON)
--   facts:   대화로 배운 사실 목록                        → store_facts (행 하나 = 사실 하나)
-- store_key 는 FE가 만드는 "업종:가게이름" (예: cafe:달빛베이커리).
CREATE TABLE stores (
    store_key  TEXT PRIMARY KEY,
    biz_type   TEXT,
    store_name TEXT,
    profile    TEXT NOT NULL DEFAULT '{}',
    prefs      TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TABLE store_facts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    store_key  TEXT NOT NULL REFERENCES stores (store_key) ON DELETE CASCADE,
    key        TEXT,
    label      TEXT NOT NULL,
    value      TEXT NOT NULL,
    source     TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (store_key, value)
);

-- 게시물이 어느 가게 것인지
ALTER TABLE posts ADD COLUMN store_key TEXT;
CREATE INDEX posts_store_key ON posts (store_key);
