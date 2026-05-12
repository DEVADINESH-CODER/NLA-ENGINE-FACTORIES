from __future__ import annotations

import json
from typing import Any

from app.db_rw import execute_rw, fetch_rw


async def record_query(
    user_id: int,
    query_text: str,
    intent: dict[str, Any],
    plant_scope: list[int] | None,
    row_count: int,
) -> None:
    await execute_rw(
        """
        INSERT INTO query_audit (user_id, query_text, intent_json, plant_scope, row_count)
        VALUES ($1, $2, $3::jsonb, $4, $5)
        """,
        user_id,
        query_text,
        json.dumps(intent, default=str),
        plant_scope,
        row_count,
    )


async def list_audits_for_principal(
    role: str,
    manager_plant_ids: list[int],
    limit: int,
) -> list[dict[str, Any]]:
    limit = min(max(limit, 1), 500)
    if role in ("admin", "analyst"):
        rows = await fetch_rw(
            """
            SELECT a.audit_id, a.user_id, u.email, a.query_text, a.intent_json, a.plant_scope,
                   a.row_count, a.created_at
            FROM query_audit a
            JOIN app_users u ON u.user_id = a.user_id
            ORDER BY a.created_at DESC
            LIMIT $1
            """,
            limit,
        )
    else:
        rows = await fetch_rw(
            """
            SELECT a.audit_id, a.user_id, u.email, a.query_text, a.intent_json, a.plant_scope,
                   a.row_count, a.created_at
            FROM query_audit a
            JOIN app_users u ON u.user_id = a.user_id
            WHERE a.plant_scope IS NOT NULL AND a.plant_scope && $2::int[]
            ORDER BY a.created_at DESC
            LIMIT $1
            """,
            limit,
            manager_plant_ids,
        )
    out: list[dict[str, Any]] = []
    for r in rows:
        intent = r["intent_json"]
        if isinstance(intent, str):
            intent = json.loads(intent)
        ps = list(r["plant_scope"]) if r["plant_scope"] else None
        out.append(
            {
                "audit_id": r["audit_id"],
                "user_id": r["user_id"],
                "email": r["email"],
                "query_text": r["query_text"],
                "intent": intent,
                "plant_scope": ps,
                "row_count": r["row_count"],
                "created_at": r["created_at"].isoformat() if r["created_at"] else None,
            }
        )
    return out
