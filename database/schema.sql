-- Factory Analytics: operational + app auth tables (single PostgreSQL database).
-- Apply after optionally dropping old objects (see scripts/reset_public_schema.sql).

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE TABLE plants (
    plant_id   SERIAL PRIMARY KEY,
    plant_code TEXT NOT NULL UNIQUE,
    plant_name TEXT NOT NULL,
    region     TEXT
);

CREATE TABLE production_lines (
    line_id    SERIAL PRIMARY KEY,
    plant_id   INTEGER NOT NULL REFERENCES plants (plant_id) ON DELETE CASCADE,
    line_name  TEXT NOT NULL,
    UNIQUE (plant_id, line_name)
);

CREATE TABLE machines (
    machine_id SERIAL PRIMARY KEY,
    line_id    INTEGER NOT NULL REFERENCES production_lines (line_id) ON DELETE CASCADE,
    machine_code TEXT NOT NULL
);

CREATE TABLE shifts (
    shift_id   SERIAL PRIMARY KEY,
    shift_name TEXT NOT NULL UNIQUE
);

CREATE TABLE production_logs (
    log_id           SERIAL PRIMARY KEY,
    machine_id       INTEGER NOT NULL REFERENCES machines (machine_id) ON DELETE CASCADE,
    shift_id         INTEGER REFERENCES shifts (shift_id),
    production_date  DATE NOT NULL,
    units_produced   INTEGER NOT NULL CHECK (units_produced >= 0)
);

CREATE TABLE defect_logs (
    log_id        INTEGER NOT NULL REFERENCES production_logs (log_id) ON DELETE CASCADE,
    defect_type   TEXT NOT NULL,
    defect_count  INTEGER NOT NULL CHECK (defect_count >= 0),
    PRIMARY KEY (log_id, defect_type)
);

CREATE TABLE downtime_logs (
    downtime_id SERIAL PRIMARY KEY,
    machine_id  INTEGER NOT NULL REFERENCES machines (machine_id) ON DELETE CASCADE,
    start_time  TIMESTAMPTZ NOT NULL,
    end_time    TIMESTAMPTZ NOT NULL,
    reason      TEXT
);

CREATE TABLE maintenance_logs (
    maintenance_id SERIAL PRIMARY KEY,
    machine_id     INTEGER NOT NULL REFERENCES machines (machine_id) ON DELETE CASCADE,
    maintenance_date DATE NOT NULL,
    description    TEXT,
    technician     TEXT
);

-- --- App users (no JWT: sessions are signed cookies in the app) ---

CREATE TYPE app_role AS ENUM ('admin', 'manager', 'analyst');

CREATE TABLE app_users (
    user_id        SERIAL PRIMARY KEY,
    email          TEXT NOT NULL UNIQUE,
    password_hash  TEXT,
    role           app_role NOT NULL DEFAULT 'analyst',
    created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE user_plants (
    user_id  INTEGER NOT NULL REFERENCES app_users (user_id) ON DELETE CASCADE,
    plant_id INTEGER NOT NULL REFERENCES plants (plant_id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, plant_id)
);

CREATE TABLE query_audit (
    audit_id    BIGSERIAL PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES app_users (user_id) ON DELETE CASCADE,
    query_text  TEXT NOT NULL,
    intent_json JSONB,
    plant_scope INTEGER[],
    row_count   INTEGER NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_query_audit_created ON query_audit (created_at DESC);
CREATE INDEX idx_query_audit_user ON query_audit (user_id);

CREATE TABLE saved_queries (
    saved_id     SERIAL PRIMARY KEY,
    user_id      INTEGER NOT NULL REFERENCES app_users (user_id) ON DELETE CASCADE,
    name         TEXT NOT NULL,
    query_text   TEXT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, name)
);

CREATE INDEX idx_saved_queries_user ON saved_queries (user_id);
CREATE INDEX idx_saved_queries_updated ON saved_queries (user_id, updated_at DESC);
CREATE INDEX idx_production_logs_date ON production_logs (production_date);
CREATE INDEX idx_lines_plant ON production_lines (plant_id);
