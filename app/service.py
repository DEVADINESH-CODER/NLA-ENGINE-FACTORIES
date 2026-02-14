from __future__ import annotations

from fastapi import HTTPException, status

from app import db
from app.config import Settings
from app.intent_validator import validate_intent
from app.nlu.groq_client import GroqNLUError, extract_intent
from app.nlu.schemas import Intent
from app.query_enhancer import (
    assess_query_quality,
    generate_interpretation,
    generate_suggestions,
)
from app.security import assert_read_only, scrub_params
from app.sql_generator import build_sql


async def handle_nl_query(user_query: str, settings: Settings) -> dict:
    """Pipeline: NLU -> validation -> SQL -> database execution."""

    try:
        intent, model_used = await extract_intent(user_query, settings)
    except GroqNLUError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    intent = validate_intent(intent)
    sql, params = build_sql(intent)
    assert_read_only(sql)
    result_rows = await db.fetch(sql, scrub_params(params))

    # Generate human-readable interpretation
    interpretation = generate_interpretation(intent)
    
    # Generate smart suggestions based on query and results
    result_count = len(result_rows)
    suggestions = generate_suggestions(intent, result_count)
    
    # Assess query quality
    quality = assess_query_quality(intent, result_count)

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
