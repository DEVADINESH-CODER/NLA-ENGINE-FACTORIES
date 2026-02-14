from __future__ import annotations

import re
from typing import Iterable

FORBIDDEN = re.compile(r"\b(insert|update|delete|drop|alter|create)\b", re.IGNORECASE)


def assert_read_only(sql: str) -> None:
    """Guardrail to ensure we only execute read-only statements."""

    normalized = sql.strip().lower()
    if not normalized.startswith("select"):
        raise PermissionError("Only SELECT statements are allowed")
    if FORBIDDEN.search(normalized):
        raise PermissionError("Write operations are blocked")


def scrub_params(params: Iterable) -> list:
    """Clone params defensively."""

    return list(params)
