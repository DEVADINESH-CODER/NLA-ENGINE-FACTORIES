#!/usr/bin/env python3
"""
One entry point for PostgreSQL setup: reset, schema, seed, and status.

Always loads ``.env`` from the repository root (if present).

Examples (from repo root)::

    python scripts/bootstrap_db.py status
    python scripts/bootstrap_db.py apply-schema
    python scripts/bootstrap_db.py seed
    python scripts/bootstrap_db.py reset-and-seed --yes

``reset-and-seed`` runs ``scripts/reset_public_schema.sql`` (drops **public**), then
``database/schema.sql``, then the same seed as ``seed_database.py``.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import asyncpg

from db_util import ROOT, execute_sql_file, load_app_env, require_database_url
from seed_database import seed_manufacturing_and_admin

RESET_SQL = ROOT / "scripts" / "reset_public_schema.sql"
SCHEMA_SQL = ROOT / "database" / "schema.sql"


async def cmd_apply_schema() -> None:
    url = require_database_url()
    conn = await asyncpg.connect(url)
    try:
        await execute_sql_file(conn, SCHEMA_SQL)
    finally:
        await conn.close()
    print("OK: applied database/schema.sql")


async def cmd_reset_and_seed(*, confirmed: bool) -> None:
    if not confirmed:
        print(
            "This will DROP SCHEMA public CASCADE on the database in DATABASE_URL.\n"
            "Re-run with --yes to confirm.",
            file=sys.stderr,
        )
        sys.exit(1)
    url = require_database_url()
    conn = await asyncpg.connect(url)
    try:
        await execute_sql_file(conn, RESET_SQL)
    finally:
        await conn.close()
    print("OK: reset scripts/reset_public_schema.sql")

    conn = await asyncpg.connect(url)
    try:
        await execute_sql_file(conn, SCHEMA_SQL)
        print("OK: applied database/schema.sql")
        await seed_manufacturing_and_admin(conn)
    finally:
        await conn.close()


async def cmd_seed() -> None:
    url = require_database_url()
    conn = await asyncpg.connect(url)
    try:
        await seed_manufacturing_and_admin(conn)
    finally:
        await conn.close()


async def cmd_status() -> None:
    url = require_database_url()
    conn = await asyncpg.connect(url)
    try:
        tables = [
            "plants",
            "production_lines",
            "machines",
            "shifts",
            "production_logs",
            "defect_logs",
            "downtime_logs",
            "maintenance_logs",
            "app_users",
            "user_plants",
            "query_audit",
            "saved_queries",
        ]
        print(f"DATABASE_URL database status ({SCHEMA_SQL.name} model):\n")
        for t in tables:
            exists = await conn.fetchval(
                """
                SELECT EXISTS (
                    SELECT 1 FROM information_schema.tables
                    WHERE table_schema = 'public' AND table_name = $1
                )
                """,
                t,
            )
            if not exists:
                print(f"  {t:22}  (missing)")
                continue
            n = await conn.fetchval(f"SELECT COUNT(*) FROM {t}")
            print(f"  {t:22}  {n}")
    finally:
        await conn.close()


def main() -> None:
    load_app_env()
    parser = argparse.ArgumentParser(
        description="Bootstrap PostgreSQL for Factory AI (schema + optional seed).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="Show whether core tables exist and row counts")
    sub.add_parser("apply-schema", help="Execute database/schema.sql only (not destructive)")
    sub.add_parser("seed", help="Apply schema if needed, then seed when plants is empty")

    p_reset = sub.add_parser(
        "reset-and-seed",
        help="Wipe public schema, apply schema, seed sample data + admin from env",
    )
    p_reset.add_argument(
        "--yes",
        action="store_true",
        help="Required acknowledgement for destructive reset",
    )

    args = parser.parse_args()

    if args.command == "status":
        asyncio.run(cmd_status())
    elif args.command == "apply-schema":
        asyncio.run(cmd_apply_schema())
    elif args.command == "seed":
        asyncio.run(cmd_seed())
    elif args.command == "reset-and-seed":
        asyncio.run(cmd_reset_and_seed(confirmed=args.yes))
    else:
        parser.error("Unknown command")


if __name__ == "__main__":
    main()
