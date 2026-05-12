from __future__ import annotations

import logging

from fastapi import HTTPException, status

from app import db
from app.auth.principal import Principal
from app.config import Settings
from app.intent_validator import validate_intent
from app.nlu.groq_client import GroqNLUError, extract_intent
from app.query_enhancer import (
    assess_query_quality,
    generate_interpretation,
    generate_suggestions,
)
from app.security import assert_read_only, scrub_params
from app.services.audit_log import record_query
from app.services.lines_catalog import get_suggestible_line_ids
from app.services.users import line_in_plants
from app.sql_generator import build_sql

logger = logging.getLogger(__name__)

_NLU_USER_MESSAGE = (
    "We could not understand your question at the moment. "
    "Please try again in a few minutes, or contact your administrator if the problem continues."
)


async def handle_nl_query(user_query: str, settings: Settings, principal: Principal) -> dict:
    """Pipeline: NLU -> validation -> SQL -> database execution."""

    try:
        intent, model_used = await extract_intent(user_query, settings)
    except GroqNLUError as exc:
        logger.warning("Natural language interpretation failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=_NLU_USER_MESSAGE) from None

    intent = validate_intent(intent)

    allowed_plant_ids: list[int] | None = None
    if principal.role == "manager":
        allowed_plant_ids = list(principal.plant_ids)
        if not allowed_plant_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No plants assigned to this manager account",
            )
        if intent.line_number is not None:
            ok = await line_in_plants(intent.line_number, allowed_plant_ids)
            if not ok:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="That production line is not in your assigned plants",
                )

    sql, params = build_sql(intent, allowed_plant_ids=allowed_plant_ids)
    assert_read_only(sql)
    result_rows = await db.fetch(sql, scrub_params(params))

    # Generate human-readable interpretation
    interpretation = generate_interpretation(intent)
    
    result_count = len(result_rows)
    allowed_line_ids = await get_suggestible_line_ids(allowed_plant_ids)
    plant_scoped = principal.role == "manager"
    suggestions = generate_suggestions(
        intent,
        result_count,
        allowed_line_ids=allowed_line_ids,
        plant_scoped=plant_scoped,
    )
    
    # Assess query quality
    quality = assess_query_quality(intent, result_count)

    await record_query(
        principal.user_id,
        user_query,
        intent.model_dump(mode="json"),
        allowed_plant_ids,
        len(result_rows),
    )

    return {
        "intent": intent.model_dump(),
        "model_used": model_used,
        "interpretation": interpretation,
        "sql": sql,
        "params": params,
        "results": result_rows,
        "suggestions": suggestions,
        "quality": quality,
    }
