from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app import db
from app.api.schemas import AdminCreateUserBody, AdminUpdateUserBody
from app.auth.deps import require_roles
from app.auth.principal import Principal
from app.services.users import admin_update_user, create_invited_user, list_users

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/plants")
async def get_plants(_: Annotated[Principal, Depends(require_roles("admin"))]) -> dict:
    rows = await db.fetch("SELECT plant_id, plant_code, plant_name, region FROM plants ORDER BY plant_id")
    return {"plants": rows}


@router.get("/users")
async def get_users(_: Annotated[Principal, Depends(require_roles("admin"))]) -> dict:
    return {"users": await list_users()}


@router.post("/users")
async def post_user(
    body: AdminCreateUserBody,
    _: Annotated[Principal, Depends(require_roles("admin"))],
) -> dict:
    if body.role == "manager" and not body.plant_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Managers must be assigned at least one plant_id",
        )
    try:
        uid = await create_invited_user(body.email, body.role, body.plant_ids)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"ok": True, "user_id": uid, "message": "User must complete registration with the same email to set a password"}


@router.patch("/users/{user_id}")
async def patch_user(
    user_id: int,
    body: AdminUpdateUserBody,
    _: Annotated[Principal, Depends(require_roles("admin"))],
) -> dict:
    if body.role == "manager" and not body.plant_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Managers must be assigned at least one plant_id",
        )
    try:
        await admin_update_user(user_id, body.role, body.plant_ids)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"ok": True}
