from __future__ import annotations

from datetime import date

from fastapi import HTTPException, status

from app.nlu.schemas import Intent, IntentType

ALLOWED_INTENTS: set[IntentType] = {
    "defect_count",
    "defect_list",
    "production_total",
    "production_list",
    "downtime_minutes",
    "downtime_list",
    "maintenance_count",
    "maintenance_list",
}


def _validate_dates(intent: Intent) -> None:
    if intent.start_date and intent.end_date and intent.start_date > intent.end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date must be before end_date",
        )


def _normalize_dates(intent: Intent) -> Intent:
    # Only normalize if at least one date is specified to avoid open-ended scans
    if intent.start_date is None and intent.end_date is None:
        # No dates specified - allow querying all time (be careful with large datasets)
        return intent
    
    # If one date is specified, default the other to avoid partial ranges
    today = date.today()
    start = intent.start_date or today
    end = intent.end_date or start
    return intent.copy(update={"start_date": start, "end_date": end})


def validate_intent(intent: Intent) -> Intent:
    """Validate the extracted intent against business rules."""

    if intent.intent not in ALLOWED_INTENTS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported intent")

    _validate_dates(intent)
    normalized = _normalize_dates(intent)

    return normalized
