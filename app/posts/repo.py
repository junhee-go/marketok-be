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
        """INSERT INTO posts (biz_type, store_name, channels, content_type, tone, hook, caption,
                              result, meta, prompt, provider, model)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            meta.biz_type,
            meta.store_name,
            json.dumps(meta.channels, ensure_ascii=False) if meta.channels is not None else None,
            meta.content_type,
            meta.tone,
            result.get("hook") if isinstance(result.get("hook"), str) else None,
            result.get("caption") if isinstance(result.get("caption"), str) else None,
            json.dumps(result, ensure_ascii=False),
            meta.model_dump_json(by_alias=True, exclude_none=True),
            prompt,
            provider,
            model,
        ),
    )
    return cur.lastrowid


def _row(r: sqlite3.Row, full: bool) -> dict[str, Any]:
    d = {
        "id": r["id"],
        "createdAt": r["created_at"],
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
