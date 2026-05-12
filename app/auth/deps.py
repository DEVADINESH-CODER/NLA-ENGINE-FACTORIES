from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from starlette.responses import Response

from app.auth.cookie_session import create_session_token, parse_session_token
from app.auth.principal import Principal
from app.config import Settings
from app.services.users import get_principal


async def get_settings() -> Settings:
    return Settings()


async def optional_principal(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> Principal | None:
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        return None
    uid = parse_session_token(token, settings.session_secret, settings.session_max_age_seconds)
    if uid is None:
        return None
    return await get_principal(uid)


async def require_principal(
    principal: Annotated[Principal | None, Depends(optional_principal)],
) -> Principal:
    if principal is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    return principal


def require_roles(*roles: str) -> Callable[..., Principal]:
    allowed = set(roles)

    async def _dep(principal: Annotated[Principal, Depends(require_principal)]) -> Principal:
        if principal.role not in allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role")
        return principal

    return _dep


def set_session_cookie(response: Response, settings: Settings, user_id: int) -> None:
    token = create_session_token(user_id, settings.session_secret)
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_max_age_seconds,
        httponly=True,
        samesite="lax",
        secure=False,
        path="/",
    )


def clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(settings.session_cookie_name, path="/")
