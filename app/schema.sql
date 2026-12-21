-- 마케톡 DB 스키마. 앱이 시작할 때 실행되므로 모든 문장은 IF NOT EXISTS 로 쓴다.
-- 테이블은 기능을 만들면서 추가한다.

CREATE TABLE IF NOT EXISTS app_meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
