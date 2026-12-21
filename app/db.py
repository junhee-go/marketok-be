import sqlite3
from collections.abc import Iterator
from pathlib import Path

from .config import get_settings

SCHEMA = Path(__file__).with_name("schema.sql")


def connect(path: Path | None = None) -> sqlite3.Connection:
    path = path or get_settings().db_file
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(path: Path | None = None) -> None:
    with connect(path) as conn:
        conn.executescript(SCHEMA.read_text(encoding="utf-8"))


def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI 의존성: 요청마다 연결을 열고, 끝나면 커밋하고 닫는다."""
    conn = connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()
