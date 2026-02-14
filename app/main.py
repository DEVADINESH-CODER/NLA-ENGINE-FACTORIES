from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import db
from app.config import Settings
from app.service import handle_nl_query

app = FastAPI(title="Factory AI Query System", version="0.1.0")

# Simple CORS for local dev. Adjust origins as needed.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class QueryRequest(BaseModel):
    query: str


async def get_settings() -> Settings:
    return Settings()


@app.on_event("startup")
async def startup() -> None:
    settings = Settings()
    await db.init_pool(settings.database_url)


@app.on_event("shutdown")
async def shutdown() -> None:
    await db.close_pool()


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/api/query")
async def run_query(payload: QueryRequest, settings: Settings = Depends(get_settings)) -> dict:
    if not payload.query:
        raise HTTPException(status_code=400, detail="query is required")
    return await handle_nl_query(payload.query, settings)


# Serve the static demo UI
app.mount("/", StaticFiles(directory="static", html=True), name="static")
