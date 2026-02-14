from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

IntentType = Literal[
    "defect_count",
    "defect_list",
    "production_total",
    "production_list",
    "downtime_minutes",
    "downtime_list",
    "maintenance_count",
    "maintenance_list",
]


class Intent(BaseModel):
    """Structured representation of a user request extracted from the NLU model."""

    intent: IntentType
    line_number: int | None = Field(default=None)
    shift: str | None = Field(default=None, description="Shift code such as A, B, or C")
    start_date: date | None = Field(default=None)
    end_date: date | None = Field(default=None)
    limit: int | None = Field(default=50, description="Optional row limit for listings")
