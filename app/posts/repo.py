import json
import sqlite3
from typing import Any

from ..generate.models import PostMeta


def insert_post(
    conn: sqlite3.Connection,
    *,
    meta: PostMeta,
    result: dict[str, Any],
    prompt: str,
    provider: str,
    model: str,
) -> int:
    cur = conn.execute(
        """INSERT INTO posts (store_key, biz_type, store_name, channels, content_type, tone, hook, caption,
                              result, meta, prompt, provider, model)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            meta.store_key,
            meta.biz_type_value,
            meta.store_name_value,
            json.dumps(meta.channels, ensure_ascii=False) if meta.channels is not None else None,
            meta.content_type_value,
            meta.tone_value,
            _first_str(result, "hook", "title"),
            result.get("caption") if isinstance(result.get("caption"), str) else None,
            json.dumps(result, ensure_ascii=False),
            meta.model_dump_json(by_alias=True, exclude_none=True),
            prompt,
            provider,
            model,
        ),
    )
    return cur.lastrowid


def _first_str(d: dict[str, Any], *keys: str) -> str | None:
    for k in keys:
        if isinstance(d.get(k), str):
            return d[k]
    return None


def _row(r: sqlite3.Row, full: bool) -> dict[str, Any]:
    d = {
        "id": r["id"],
        "createdAt": r["created_at"],
        "storeKey": r["store_key"],
        "bizType": r["biz_type"],
        "storeName": r["store_name"],
        "channels": json.loads(r["channels"]) if r["channels"] else None,
        "contentType": r["content_type"],
        "tone": r["tone"],
        "hook": r["hook"],
        "caption": r["caption"],
        "provider": r["provider"],
        "model": r["model"],
    }
    if full:
        d |= {"result": json.loads(r["result"]), "meta": json.loads(r["meta"]), "prompt": r["prompt"]}
    return d


def list_posts(conn: sqlite3.Connection, limit: int = 20, offset: int = 0) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM posts ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset)
    ).fetchall()
    return [_row(r, full=False) for r in rows]


def get_post(conn: sqlite3.Connection, post_id: int) -> dict[str, Any] | None:
    r = conn.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()
    return _row(r, full=True) if r else None
