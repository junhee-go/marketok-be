import json
import sqlite3
from typing import Any

from .models import Fact, Memory

NOW = "strftime('%Y-%m-%dT%H:%M:%fZ', 'now')"


def _ensure_store(conn: sqlite3.Connection, store_key: str, biz_type: str, store_name: str) -> None:
    conn.execute(
        f"""INSERT INTO stores (store_key, biz_type, store_name) VALUES (?, ?, ?)
            ON CONFLICT (store_key) DO UPDATE SET
              biz_type = excluded.biz_type,
              store_name = COALESCE(NULLIF(excluded.store_name, ''), stores.store_name),
              updated_at = {NOW}""",
        (store_key, biz_type, store_name),
    )


def get_memory(conn: sqlite3.Connection, store_key: str) -> Memory | None:
    row = conn.execute("SELECT profile, prefs FROM stores WHERE store_key = ?", (store_key,)).fetchone()
    if row is None:
        return None
    facts = conn.execute(
        "SELECT key, label, value, source FROM store_facts WHERE store_key = ? ORDER BY id", (store_key,)
    ).fetchall()
    return Memory(
        profile=json.loads(row["profile"]),
        prefs=json.loads(row["prefs"]),
        facts=[Fact(key=f["key"], label=f["label"], value=f["value"], source=f["source"]) for f in facts],
    )


def save_memory(
    conn: sqlite3.Connection,
    *,
    store_key: str,
    biz_type: str,
    store_name: str,
    profile: dict[str, str],
    prefs: dict[str, Any],
    facts: list[Fact],
) -> Memory:
    """가게 기억 전체를 보낸 내용으로 바꾼다."""
    _ensure_store(conn, store_key, biz_type, store_name)
    conn.execute(
        f"UPDATE stores SET profile = ?, prefs = ?, updated_at = {NOW} WHERE store_key = ?",
        (json.dumps(profile, ensure_ascii=False), json.dumps(prefs, ensure_ascii=False), store_key),
    )
    conn.execute("DELETE FROM store_facts WHERE store_key = ?", (store_key,))
    for f in facts:
        _insert_fact(conn, store_key, f)
    return get_memory(conn, store_key)


def add_fact(conn: sqlite3.Connection, *, store_key: str, biz_type: str, store_name: str, fact: Fact) -> Memory:
    """사실 하나를 더한다. 같은 내용(value)이 이미 있으면 그대로 둔다."""
    _ensure_store(conn, store_key, biz_type, store_name)
    _insert_fact(conn, store_key, fact)
    return get_memory(conn, store_key)


def _insert_fact(conn: sqlite3.Connection, store_key: str, f: Fact) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO store_facts (store_key, key, label, value, source) VALUES (?, ?, ?, ?, ?)",
        (store_key, f.key, f.label, f.value, f.source),
    )
