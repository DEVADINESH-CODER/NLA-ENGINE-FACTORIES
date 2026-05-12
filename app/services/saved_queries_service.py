from __future__ import annotations

import asyncpg

from app import db_rw


async def list_saved(user_id: int) -> list[dict]:
    rows = await db_rw.fetch_rw(
        """
        SELECT saved_id, name, query_text, created_at, updated_at
        FROM saved_queries
        WHERE user_id = $1
        ORDER BY updated_at DESC
        """,
        user_id,
    )
    out: list[dict] = []
    for r in rows:
        d = dict(r)
        if d.get("created_at") is not None:
            d["created_at"] = d["created_at"].isoformat()
        if d.get("updated_at") is not None:
            d["updated_at"] = d["updated_at"].isoformat()
        out.append(d)
    return out


async def create_saved(user_id: int, name: str, query_text: str) -> dict:
    try:
        row = await db_rw.fetchrow_rw(
            """
            INSERT INTO saved_queries (user_id, name, query_text)
            VALUES ($1, $2, $3)
            RETURNING saved_id, name, query_text, created_at, updated_at
            """,
            user_id,
            name.strip(),
            query_text.strip(),
        )
    except asyncpg.UniqueViolationError as exc:
        raise ValueError("A saved query with this name already exists.") from exc
    assert row is not None
    d = dict(row)
    d["created_at"] = d["created_at"].isoformat()
    d["updated_at"] = d["updated_at"].isoformat()
    return d


async def update_saved(user_id: int, saved_id: int, *, name: str | None, query_text: str | None) -> dict | None:
    if name is None and query_text is None:
        return await get_one(user_id, saved_id)
    cur = await get_one(user_id, saved_id)
    if not cur:
        return None
    new_name = name.strip() if name is not None else cur["name"]
    new_q = query_text.strip() if query_text is not None else cur["query_text"]
    try:
        row = await db_rw.fetchrow_rw(
            """
            UPDATE saved_queries
            SET name = $3, query_text = $4, updated_at = NOW()
            WHERE saved_id = $1 AND user_id = $2
            RETURNING saved_id, name, query_text, created_at, updated_at
            """,
            saved_id,
            user_id,
            new_name,
            new_q,
        )
    except asyncpg.UniqueViolationError as exc:
        raise ValueError("A saved query with this name already exists.") from exc
    if not row:
        return None
    d = dict(row)
    d["created_at"] = d["created_at"].isoformat()
    d["updated_at"] = d["updated_at"].isoformat()
    return d


async def get_one(user_id: int, saved_id: int) -> dict | None:
    row = await db_rw.fetchrow_rw(
        """
        SELECT saved_id, name, query_text, created_at, updated_at
        FROM saved_queries
        WHERE saved_id = $1 AND user_id = $2
        """,
        saved_id,
        user_id,
    )
    if not row:
        return None
    d = dict(row)
    d["created_at"] = d["created_at"].isoformat()
    d["updated_at"] = d["updated_at"].isoformat()
    return d


async def delete_saved(user_id: int, saved_id: int) -> bool:
    status = await db_rw.execute_rw(
        "DELETE FROM saved_queries WHERE saved_id = $1 AND user_id = $2",
        saved_id,
        user_id,
    )
    return status != "DELETE 0"
