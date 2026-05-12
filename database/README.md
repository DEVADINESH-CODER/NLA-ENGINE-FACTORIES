# Database layout

This folder holds the **canonical schema** and **seed configuration** for the Factory AI app. Runtime uses the same PostgreSQL database for:

- Manufacturing facts (plants, lines, machines, logs)
- App tables (`app_users`, `user_plants`, `query_audit`)

## Where login users live

Application users (email, password hash, role) are in PostgreSQL table **`app_users`**. Plant assignments for managers are in **`user_plants`**. Query history is in **`query_audit`**. There is no separate user database file.

## Files

| File | Purpose |
|------|--------|
| `schema.sql` | Full DDL: extensions, operational tables, enums, auth tables, indexes |
| `seed_config.json` | Knobs for the Python seeder (plant/line counts, ~10k production rows, etc.) |

## Scripts (repo root)

All commands load `.env` from the project root when `python-dotenv` is installed.

| Command | What it does |
|--------|----------------|
| `python scripts/bootstrap_db.py status` | Show which tables exist and row counts |
| `python scripts/bootstrap_db.py apply-schema` | Run `schema.sql` only (fails if objects already exist) |
| `python scripts/bootstrap_db.py seed` | Apply schema if `plants` is missing; insert sample data if `plants` is empty |
| `python scripts/bootstrap_db.py reset-and-seed --yes` | **Destructive:** `DROP SCHEMA public CASCADE`, then schema + seed |

Destructive reset is implemented as `scripts/reset_public_schema.sql`. Use only on a **dedicated** database.

## Environment for seeding

`SEED_ADMIN_EMAIL` and `SEED_ADMIN_PASSWORD` must be set in `.env` or the environment before `seed` or `reset-and-seed`. Passwords are never hard-coded in scripts.

## Optional: `psql`

You can still apply SQL manually:

```bash
psql "$DATABASE_URL" -f scripts/reset_public_schema.sql
psql "$DATABASE_URL" -f database/schema.sql
```

The Python bootstrap is recommended on Windows so you do not depend on `psql` being on `PATH`.
