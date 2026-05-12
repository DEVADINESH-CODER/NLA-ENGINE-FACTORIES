from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.auth.deps import require_principal, require_roles
from app.auth.principal import Principal
from app.services.audit_log import list_audits_for_principal

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("/queries")
async def audit_queries(
    principal: Annotated[Principal, Depends(require_roles("admin", "manager", "analyst"))],
    limit: int = Query(default=100, ge=1, le=500),
) -> dict:
    rows = await list_audits_for_principal(
        principal.role,
        list(principal.plant_ids),
        limit,
    )
    return {"items": rows}
