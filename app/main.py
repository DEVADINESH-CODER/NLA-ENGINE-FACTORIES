from __future__ import annotations

import logging
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import db, db_rw
from app.api.admin_routes import router as admin_router
from app.api.audit_routes import router as audit_router
from app.api.auth_routes import router as auth_router
from app.api.export_routes import router as export_router
from app.api.saved_routes import router as saved_router
from app.auth.deps import get_settings, require_roles
from app.auth.principal import Principal
from app.config import Settings
from app.service import handle_nl_query

logger = logging.getLogger(__name__)

app = FastAPI(title="Factory AI Query System", version="0.2.0")


@app.exception_handler(Exception)
async def unhandled_exception(_request: Request, exc: Exception) -> JSONResponse:
    """Return JSON for unhandled errors (HTTPException uses FastAPI's own JSON handler)."""
    logger.exception("Unhandled server error", exc_info=exc)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Something went wrong on the server. Please try again or contact your administrator.",
        },
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class QueryRequest(BaseModel):
    query: str


@app.on_event("startup")
async def startup() -> None:
    settings = Settings()
    await db.init_pool(settings.database_url)
    await db_rw.init_rw_pool(settings.database_url)


@app.on_event("shutdown")
async def shutdown() -> None:
    await db.close_pool()
    await db_rw.close_rw_pool()


app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(audit_router)
app.include_router(saved_router)
app.include_router(export_router)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/api/query")
async def run_query(
    payload: QueryRequest,
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_roles("admin", "manager"))],
) -> dict:
    if not payload.query:
        raise HTTPException(status_code=400, detail="query is required")
    return await handle_nl_query(payload.query, settings, principal)


app.mount("/", StaticFiles(directory="static", html=True), name="static")
