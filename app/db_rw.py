from __future__ import annotations

import asyncpg

_pool_rw: asyncpg.Pool | None = None


async def init_rw_pool(database_url: str) -> None:
    global _pool_rw
    if _pool_rw:
        return
    _pool_rw = await asyncpg.create_pool(
        database_url,
        min_size=1,
        max_size=8,
        command_timeout=30,
    )


async def close_rw_pool() -> None:
    global _pool_rw
    if _pool_rw:
        await _pool_rw.close()
        _pool_rw = None


async def fetchrow_rw(sql: str, *args: object) -> asyncpg.Record | None:
    if not _pool_rw:
        raise RuntimeError("RW pool is not initialized")
    async with _pool_rw.acquire() as conn:
        return await conn.fetchrow(sql, *args)


async def fetch_rw(sql: str, *args: object) -> list[asyncpg.Record]:
    if not _pool_rw:
        raise RuntimeError("RW pool is not initialized")
    async with _pool_rw.acquire() as conn:
        rows = await conn.fetch(sql, *args)
        return list(rows)


async def execute_rw(sql: str, *args: object) -> str:
    if not _pool_rw:
        raise RuntimeError("RW pool is not initialized")
    async with _pool_rw.acquire() as conn:
        return await conn.execute(sql, *args)
