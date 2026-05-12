"""Read-only helpers for production line metadata (suggestions, UI)."""

from __future__ import annotations

from app import db


async def get_suggestible_line_ids(allowed_plant_ids: list[int] | None, *, limit: int = 12) -> list[int]:
    """
    Line IDs to offer in follow-up chips.

    * ``None`` plants: global scope (admin / analyst) — first ``limit`` lines by id.
    * Non-empty list: only lines in those plants.
    * Empty list: no lines (return []).
    """
    if allowed_plant_ids is not None and len(allowed_plant_ids) == 0:
        return []
    if allowed_plant_ids is None:
        rows = await db.fetch(
            "SELECT line_id FROM production_lines ORDER BY line_id LIMIT $1",
            [limit],
        )
    else:
        rows = await db.fetch(
            """
            SELECT line_id FROM production_lines
            WHERE plant_id = ANY($1::int[])
            ORDER BY line_id
            LIMIT $2
            """,
            [allowed_plant_ids, limit],
        )
    return [int(r["line_id"]) for r in rows]
