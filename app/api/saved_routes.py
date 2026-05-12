from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.schemas import SavedQueryCreate, SavedQueryUpdate
from app.auth.deps import require_roles
from app.auth.principal import Principal
from app.services import saved_queries_service as sq

router = APIRouter(prefix="/api/saved-queries", tags=["saved-queries"])


@router.get("")
async def list_saved(
    principal: Annotated[Principal, Depends(require_roles("admin", "manager"))],
) -> dict:
    items = await sq.list_saved(principal.user_id)
    return {"items": items}


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_saved(
    body: SavedQueryCreate,
    principal: Annotated[Principal, Depends(require_roles("admin", "manager"))],
) -> dict:
    try:
        row = await sq.create_saved(principal.user_id, body.name, body.query_text)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return row


@router.patch("/{saved_id}")
async def update_saved(
    saved_id: int,
    body: SavedQueryUpdate,
    principal: Annotated[Principal, Depends(require_roles("admin", "manager"))],
) -> dict:
    if body.name is None and body.query_text is None:
        raise HTTPException(status_code=400, detail="Provide name and/or query_text to update")
    try:
        row = await sq.update_saved(
            principal.user_id,
            saved_id,
            name=body.name,
            query_text=body.query_text,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved query not found")
    return row


@router.delete("/{saved_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_saved(
    saved_id: int,
    principal: Annotated[Principal, Depends(require_roles("admin", "manager"))],
) -> None:
    ok = await sq.delete_saved(principal.user_id, saved_id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved query not found")
