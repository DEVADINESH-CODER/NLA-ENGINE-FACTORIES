"""
Populate PostgreSQL with manufacturing sample data from database/seed_config.json.

Loads ``.env`` from the repo root. Requires DATABASE_URL, SEED_ADMIN_EMAIL, SEED_ADMIN_PASSWORD.

Prefer the unified CLI (same options, clearer flow)::

    python scripts/bootstrap_db.py seed

Or::

    python scripts/seed_database.py
"""
from __future__ import annotations

import asyncio
import json
import os
import random
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import asyncpg
import bcrypt

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from db_util import ROOT, execute_sql_file, load_app_env, require_database_url

CONFIG_PATH = ROOT / "database" / "seed_config.json"
SCHEMA_PATH = ROOT / "database" / "schema.sql"


def _load_config() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def _hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


async def seed_manufacturing_and_admin(conn: asyncpg.Connection) -> None:
    """
    Ensure ``database/schema.sql`` is applied if ``plants`` is missing, then insert
    sample rows when ``plants`` is empty. Creates or updates the seed admin user.
    """
    admin_email = os.environ.get("SEED_ADMIN_EMAIL", "").strip().lower()
    admin_password = os.environ.get("SEED_ADMIN_PASSWORD", "")
    if not admin_email or not admin_password:
        print("SEED_ADMIN_EMAIL and SEED_ADMIN_PASSWORD must be set (no default passwords).", file=sys.stderr)
        sys.exit(1)

    reg = await conn.fetchval("SELECT to_regclass('public.plants')")
    if not reg:
        await execute_sql_file(conn, SCHEMA_PATH)
        print("Applied database/schema.sql (plants table was missing).")

    if await conn.fetchval("SELECT COUNT(*) FROM plants") > 0:
        print("Plants already present; skipping data seed. Use: python scripts/bootstrap_db.py reset-and-seed --yes")
        return

    cfg = _load_config()
    n_plants = int(cfg["plants"])
    lines_per = int(cfg["lines_per_plant"])
    machines_per_line = int(cfg["machines_per_line"])
    shift_names = list(cfg["shifts"])
    n_prod = int(cfg["production_log_rows"])
    n_down = int(cfg["downtime_rows"])
    n_maint = int(cfg["maintenance_rows"])
    defect_p = float(cfg["defect_probability"])

    random.seed(42)

    regions = ["North", "South", "East", "West", "Central"]
    for p in range(1, n_plants + 1):
        await conn.execute(
            """
            INSERT INTO plants (plant_code, plant_name, region)
            VALUES ($1, $2, $3)
            """,
            f"P{p:02d}",
            f"Plant {p}",
            random.choice(regions),
        )

    plant_ids = [r["plant_id"] for r in await conn.fetch("SELECT plant_id FROM plants ORDER BY plant_id")]

    for pl in plant_ids:
        for ln in range(1, lines_per + 1):
            await conn.execute(
                """
                INSERT INTO production_lines (plant_id, line_name)
                VALUES ($1, $2)
                """,
                pl,
                f"Line {ln}",
            )

    line_rows = await conn.fetch("SELECT line_id FROM production_lines ORDER BY line_id")
    line_ids = [r["line_id"] for r in line_rows]

    machine_ids: list[int] = []
    for lid in line_ids:
        for m in range(1, machines_per_line + 1):
            mid = await conn.fetchval(
                """
                INSERT INTO machines (line_id, machine_code)
                VALUES ($1, $2)
                RETURNING machine_id
                """,
                lid,
                f"M{m}",
            )
            machine_ids.append(mid)

    for name in shift_names:
        await conn.execute(
            "INSERT INTO shifts (shift_name) VALUES ($1) ON CONFLICT (shift_name) DO NOTHING",
            name,
        )
    shift_rows = await conn.fetch("SELECT shift_id, shift_name FROM shifts ORDER BY shift_id")
    shift_id_by_name = {r["shift_name"]: r["shift_id"] for r in shift_rows}
    shift_ids = list(shift_id_by_name.values())

    today = date.today()
    start_range = today - timedelta(days=365)

    prod_batch: list[tuple] = []
    for _ in range(n_prod):
        mid = random.choice(machine_ids)
        sid = random.choice(shift_ids)
        d = start_range + timedelta(days=random.randint(0, 365))
        units = random.randint(50, 1200)
        prod_batch.append((mid, sid, d, units))

    await conn.executemany(
        """
        INSERT INTO production_logs (machine_id, shift_id, production_date, units_produced)
        VALUES ($1, $2, $3, $4)
        """,
        prod_batch,
    )

    log_ids = [r["log_id"] for r in await conn.fetch("SELECT log_id FROM production_logs")]
    defect_types = ["scratch", "dent", "dimension", "contamination", "paint", "assembly"]

    defect_rows: list[tuple] = []
    for lid in log_ids:
        if random.random() > defect_p:
            continue
        k = random.randint(1, 2)
        for _ in range(k):
            defect_rows.append((lid, random.choice(defect_types), random.randint(1, 15)))
    if defect_rows:
        await conn.executemany(
            """
            INSERT INTO defect_logs (log_id, defect_type, defect_count)
            VALUES ($1, $2, $3)
            ON CONFLICT (log_id, defect_type) DO NOTHING
            """,
            defect_rows,
        )

    down_batch: list[tuple] = []
    for _ in range(n_down):
        mid = random.choice(machine_ids)
        day_offset = random.randint(0, 365)
        base = datetime.now(timezone.utc) - timedelta(days=day_offset)
        start = base.replace(hour=random.randint(0, 20), minute=random.randint(0, 59), second=0, microsecond=0)
        mins = random.randint(15, 480)
        end = start + timedelta(minutes=mins)
        reason = random.choice(["jam", "changeover", "material", "breakdown", "planned", "quality_hold"])
        down_batch.append((mid, start, end, reason))
    await conn.executemany(
        """
        INSERT INTO downtime_logs (machine_id, start_time, end_time, reason)
        VALUES ($1, $2, $3, $4)
        """,
        down_batch,
    )

    maint_batch: list[tuple] = []
    for _ in range(n_maint):
        mid = random.choice(machine_ids)
        d = start_range + timedelta(days=random.randint(0, 365))
        desc = random.choice(["PM", "Calibration", "Belt replace", "Sensor", "Lubrication"])
        tech = random.choice(["Team A", "Team B", "Contractor"])
        maint_batch.append((mid, d, desc, tech))
    await conn.executemany(
        """
        INSERT INTO maintenance_logs (machine_id, maintenance_date, description, technician)
        VALUES ($1, $2, $3, $4)
        """,
        maint_batch,
    )

    pw_hash = _hash_password(admin_password)
    await conn.execute(
        """
        INSERT INTO app_users (email, password_hash, role)
        VALUES ($1, $2, 'admin')
        ON CONFLICT (email) DO NOTHING
        """,
        admin_email,
        pw_hash,
    )

    uid = await conn.fetchval("SELECT user_id FROM app_users WHERE email = $1", admin_email)
    if uid:
        for pid in plant_ids:
            await conn.execute(
                """
                INSERT INTO user_plants (user_id, plant_id) VALUES ($1, $2)
                ON CONFLICT (user_id, plant_id) DO NOTHING
                """,
                uid,
                pid,
            )

    print(
        f"Seed complete: {n_plants} plants, {len(line_ids)} lines, {len(machine_ids)} machines, "
        f"{n_prod} production_logs, admin {admin_email}"
    )


async def _main() -> None:
    load_app_env()
    url = require_database_url()
    conn = await asyncpg.connect(url)
    try:
        await seed_manufacturing_and_admin(conn)
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(_main())
