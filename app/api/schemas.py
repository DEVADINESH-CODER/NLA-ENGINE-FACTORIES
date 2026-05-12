from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field


class EmailPasswordBody(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=256)


class ChangePasswordBody(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=8, max_length=256)


class AdminCreateUserBody(BaseModel):
    email: EmailStr
    role: Literal["manager", "analyst"]
    plant_ids: list[int] = Field(default_factory=list)


class AdminUpdateUserBody(BaseModel):
    role: Literal["admin", "manager", "analyst"]
    plant_ids: list[int] = Field(default_factory=list)


class SavedQueryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    query_text: str = Field(min_length=1, max_length=8000)


class SavedQueryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    query_text: str | None = Field(default=None, min_length=1, max_length=8000)


class ExportPdfBody(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    subtitle: str | None = Field(default=None, max_length=400)
    columns: list[str] = Field(min_length=1, max_length=32)
    rows: list[dict[str, Any]] = Field(min_length=0, max_length=500)
