from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.api.schemas import ChangePasswordBody, EmailPasswordBody
from app.auth.deps import (
    clear_session_cookie,
    get_settings,
    require_principal,
    set_session_cookie,
)
from app.auth.principal import Principal
from app.config import Settings
from app.auth.passwords import verify_password
from app.services.users import authenticate, get_user_by_email, register_or_complete, set_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register")
async def register(
    body: EmailPasswordBody,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict:
    try:
        principal, reg_status = await register_or_complete(
            body.email,
            body.password,
            default_role=settings.default_registration_role,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    set_session_cookie(response, settings, principal.user_id)
    return {
        "ok": True,
        "registration": reg_status,
        "user": {"email": principal.email, "role": principal.role},
    }


@router.post("/login")
async def login(
    body: EmailPasswordBody,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict:
    principal = await authenticate(body.email, body.password)
    if principal is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    set_session_cookie(response, settings, principal.user_id)
    return {"ok": True, "user": {"email": principal.email, "role": principal.role}}


@router.post("/logout")
async def logout(
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict:
    clear_session_cookie(response, settings)
    return {"ok": True}


@router.get("/me")
async def me(principal: Annotated[Principal, Depends(require_principal)]) -> dict:
    return {
        "user_id": principal.user_id,
        "email": principal.email,
        "role": principal.role,
        "plant_ids": list(principal.plant_ids),
    }


@router.post("/change-password")
async def change_password(
    body: ChangePasswordBody,
    principal: Annotated[Principal, Depends(require_principal)],
) -> dict:
    row = await get_user_by_email(principal.email)
    if not row or not row["password_hash"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No password set")

    if not verify_password(body.current_password, row["password_hash"]):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    await set_password(principal.user_id, body.new_password)
    return {"ok": True}
