"""
Shared helpers for database scripts (asyncpg, .env, SQL file execution).

asyncpg expects statements without a trailing semicolon.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_app_env() -> None:
    """Load ``.env`` from the repository root if python-dotenv is installed."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv(ROOT / ".env")


def require_database_url() -> str:
    load_app_env()
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        print("DATABASE_URL is missing. Set it in .env or the environment.", file=sys.stderr)
        sys.exit(1)
    return url


def split_sql_statements(sql: str) -> list[str]:
    """Split a SQL file into executable statements (no trailing semicolons)."""
    sql = sql.replace("\r\n", "\n").replace("\r", "\n")
    lines_out: list[str] = []
    for line in sql.split("\n"):
        t = line.strip()
        if not t or t.startswith("--"):
            continue
        cut = line
        if "--" in line:
            i = line.index("--")
            before = line[:i]
            if before.count("'") % 2 == 0:
                cut = before.rstrip()
        if cut.strip():
            lines_out.append(cut)
    text = "\n".join(lines_out)
    parts = [p.strip() for p in text.split(";") if p.strip()]
    return [p.rstrip(";").strip() for p in parts if p.strip()]


async def execute_sql_file(conn, path: Path) -> None:
    """Run every statement in a .sql file (DDL-safe for this repo's files)."""
    raw = path.read_text(encoding="utf-8")
    for stmt in split_sql_statements(raw):
        await conn.execute(stmt)
