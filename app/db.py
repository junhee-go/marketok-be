"""SQLite 연결과 마이그레이션.

스키마 변경은 app/migrations/ 에 번호를 붙인 SQL 파일을 추가하는 것으로 한다 (예: 003_add_xxx.sql).
DB는 지금 몇 번까지 적용됐는지 PRAGMA user_version 에 기억하고, 서버가 켜질 때 아직 안 적용된 파일만 순서대로 실행한다.
이미 적용된 파일은 고치지 말고, 바꿀 게 있으면 새 파일을 추가한다.
"""

import re
import sqlite3
from collections.abc import Iterator
from pathlib import Path

from .config import get_settings

MIGRATIONS = Path(__file__).with_name("migrations")


def connect(path: Path | None = None) -> sqlite3.Connection:
    path = path or get_settings().db_file
    path.parent.mkdir(parents=True, exist_ok=True)
    # 요청 하나가 연결 하나를 순서대로만 쓰지만, FastAPI가 의존성과 async 엔드포인트를
    # 다른 스레드에서 돌릴 수 있어서 스레드 검사를 끈다.
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def migrations() -> list[tuple[int, Path]]:
    found = []
    for f in MIGRATIONS.glob("*.sql"):
        m = re.match(r"(\d+)_", f.name)
        if m:
            found.append((int(m.group(1)), f))
    found.sort()
    numbers = [n for n, _ in found]
    if numbers != list(range(1, len(numbers) + 1)):
        raise RuntimeError(f"마이그레이션 번호가 1부터 빠짐없이 이어져야 해요: {numbers}")
    return found


def init_db(path: Path | None = None) -> int:
    """안 적용된 마이그레이션을 적용하고, 적용 후 버전을 돌려준다."""
    conn = connect(path)
    try:
        current = conn.execute("PRAGMA user_version").fetchone()[0]
        for n, f in migrations():
            if n <= current:
                continue
            sql = f.read_text(encoding="utf-8")
            conn.executescript(f"BEGIN;\n{sql}\nPRAGMA user_version = {n};\nCOMMIT;")
            current = n
        return current
    finally:
        conn.close()


def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI 의존성: 요청마다 연결을 열고, 끝나면 커밋하고 닫는다."""
    conn = connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()
