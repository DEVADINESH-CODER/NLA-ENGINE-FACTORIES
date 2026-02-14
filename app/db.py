from __future__ import annotations

import asyncpg

_pool: asyncpg.Pool | None = None


async def init_pool(database_url: str) -> None:
    global _pool
    if _pool:
        return
    _pool = await asyncpg.create_pool(
        database_url,
        server_settings={"default_transaction_read_only": "on"},
        command_timeout=30,
        min_size=1,
        max_size=10,
    )


async def close_pool() -> None:
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


async def fetch(sql: str, params: list | None = None) -> list[dict]:
    if not _pool:
        raise RuntimeError("Database pool is not initialized")

    async with _pool.acquire() as conn:
        rows = await conn.fetch(sql, *(params or []))
        return [dict(row) for row in rows]
