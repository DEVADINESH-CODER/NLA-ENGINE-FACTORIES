-- Per-user saved natural-language questions (not executed SQL).
CREATE TABLE IF NOT EXISTS saved_queries (
    saved_id     SERIAL PRIMARY KEY,
    user_id      INTEGER NOT NULL REFERENCES app_users (user_id) ON DELETE CASCADE,
    name         TEXT NOT NULL,
    query_text   TEXT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, name)
);

CREATE INDEX IF NOT EXISTS idx_saved_queries_user ON saved_queries (user_id);
CREATE INDEX IF NOT EXISTS idx_saved_queries_updated ON saved_queries (user_id, updated_at DESC);

