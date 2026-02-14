from __future__ import annotations

import calendar
import json
import logging
from datetime import date, timedelta
from typing import Any

import httpx
from pydantic import ValidationError

from app.config import Settings
from app.nlu.schemas import Intent

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
logger = logging.getLogger(__name__)


def _build_system_prompt() -> str:
    """Build system prompt with current date context for relative date parsing."""
    today = date.today()
    yesterday = today - timedelta(days=1)
    tomorrow = today + timedelta(days=1)
    week_start = today - timedelta(days=7)
    week_end = today - timedelta(days=1)
    
    # Current month: first day to last day (properly handling month-end)
    month_start = today.replace(day=1)
    last_day = calendar.monthrange(today.year, today.month)[1]
    month_end = today.replace(day=last_day)
    
    return f"""You are a deterministic intent extractor for factory operations.
Return ONLY compact JSON with keys: intent, line_number, shift, start_date, end_date, limit.

INTENT SELECTION RULES (CRITICAL - Follow these patterns exactly):

1. DEFECTS:
   - "how many defects", "defect count", "total defects", "count of defects", "number of defects" → defect_count
   - "what defects", "show defects", "list defects", "which defects", "defect types", "defect details" → defect_list

2. PRODUCTION:
   - "production total", "total production", "how much produced", "production count", "units produced" → production_total
   - "production details", "show production", "list production", "production records", "production logs" → production_list

3. DOWNTIME:
   - "downtime minutes", "total downtime", "how much downtime", "downtime duration" → downtime_minutes
   - "show downtime", "list downtime", "downtime events", "downtime records", "downtime details" → downtime_list

4. MAINTENANCE:
   - "maintenance count", "how many maintenance", "total maintenance", "number of maintenance" → maintenance_count
   - "maintenance on", "show maintenance", "list maintenance", "maintenance events", "maintenance details", "maintenance records" → maintenance_list

KEY DISTINCTION:
- COUNT/TOTAL/HOW MANY = aggregate intent (count, total, minutes)
- SHOW/LIST/WHAT/WHICH/DETAILS/EVENTS/RECORDS = list intent (individual records)

Date Rules:
- ALWAYS use YYYY-MM-DD format or null. Convert relative dates to actual ISO dates.
  Today is {today.isoformat()}.
  Yesterday = {yesterday.isoformat()}
  Tomorrow = {tomorrow.isoformat()}
  Last week = start: {week_start.isoformat()}, end: {week_end.isoformat()}
  This month = start: {month_start.isoformat()}, end: {month_end.isoformat()}
- shift: use the code if mentioned (A/B/C), else null.
- line_number: integer if a line is referenced, else null.
- limit: integer if specified, else null (defaults to 50).

EXAMPLES:

User: "maintenance count on line 10"
{{"intent": "maintenance_count", "line_number": 10, "shift": null, "start_date": null, "end_date": null, "limit": null}}

User: "maintenance on line 10"
{{"intent": "maintenance_list", "line_number": 10, "shift": null, "start_date": null, "end_date": null, "limit": null}}

User: "How many defects on line 3?"
{{"intent": "defect_count", "line_number": 3, "shift": null, "start_date": null, "end_date": null, "limit": null}}

User: "What are the defects on line 1"
{{"intent": "defect_list", "line_number": 1, "shift": null, "start_date": null, "end_date": null, "limit": null}}

User: "Show downtime yesterday"
{{"intent": "downtime_list", "line_number": null, "shift": null, "start_date": "{yesterday.isoformat()}", "end_date": "{yesterday.isoformat()}", "limit": null}}

User: "Total downtime minutes for line 5"
{{"intent": "downtime_minutes", "line_number": 5, "shift": null, "start_date": null, "end_date": null, "limit": null}}

User: "Production total for line 2 last week"
{{"intent": "production_total", "line_number": 2, "shift": null, "start_date": "{week_start.isoformat()}", "end_date": "{week_end.isoformat()}", "limit": null}}

User: "List production for line 3"
{{"intent": "production_list", "line_number": 3, "shift": null, "start_date": null, "end_date": null, "limit": null}}

User: "Maintenance for line 10 in this month"
{{"intent": "maintenance_list", "line_number": 10, "shift": null, "start_date": "{month_start.isoformat()}", "end_date": "{month_end.isoformat()}", "limit": null}}

User: "Defect count this month"
{{"intent": "defect_count", "line_number": null, "shift": null, "start_date": "{month_start.isoformat()}", "end_date": "{month_end.isoformat()}", "limit": null}}
"""


class GroqNLUError(RuntimeError):
    """Raised when Groq returns an unexpected response."""


async def _try_model(
    query: str,
    model: str,
    api_key: str,
    timeout: float
) -> tuple[Intent, str]:
    """Try to extract intent using a specific model.
    
    Returns:
        Tuple of (Intent, model_name) if successful
        
    Raises:
        httpx.HTTPError or ValidationError if the model fails
    """
    payload: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": _build_system_prompt()},
            {"role": "user", "content": query},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.0,
    }

    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(
            GROQ_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            json=payload,
        )

    response.raise_for_status()
    content = response.json()
    message_content = content["choices"][0]["message"]["content"]
    intent_payload = json.loads(message_content)
    intent = Intent(**intent_payload)
    
    return intent, model


async def extract_intent(query: str, settings: Settings) -> tuple[Intent, str]:
    """Call Groq to extract structured intent from natural language.
    
    Automatically tries fallback models if primary model fails.
    
    Returns:
        Tuple of (Intent, model_used)
        
    Raises:
        GroqNLUError if all models fail
    """

    if not settings.groq_api_key:
        raise GroqNLUError("GROQ_API_KEY is not configured")

    # Build list of models to try (primary + fallbacks)
    models_to_try = [settings.groq_model] + settings.groq_fallback_models
    
    last_error = None
    errors_log = []
    
    for model_name in models_to_try:
        try:
            logger.info(f"Attempting to use model: {model_name}")
            intent, used_model = await _try_model(
                query,
                model_name,
                settings.groq_api_key,
                settings.request_timeout
            )
            
            if used_model != settings.groq_model:
                logger.warning(f"Primary model failed, successfully used fallback: {used_model}")
            
            return intent, used_model
            
        except httpx.HTTPStatusError as exc:
            error_detail = exc.response.text if hasattr(exc.response, 'text') else str(exc)
            error_msg = f"{model_name}: HTTP {exc.response.status_code} - {error_detail[:100]}"
            logger.warning(f"Model {model_name} failed: {error_msg}")
            errors_log.append(error_msg)
            last_error = exc
            
            # Don't retry on 401/403 (auth errors) - will fail for all models
            if exc.response.status_code in (401, 403):
                raise GroqNLUError(f"Authentication failed: {error_detail}") from exc
            
            continue
            
        except (KeyError, json.JSONDecodeError, ValidationError, httpx.RequestError) as exc:
            error_msg = f"{model_name}: {type(exc).__name__} - {str(exc)[:100]}"
            logger.warning(f"Model {model_name} failed: {error_msg}")
            errors_log.append(error_msg)
            last_error = exc
            continue
    
    # All models failed
    error_summary = "\n".join(f"  - {e}" for e in errors_log)
    raise GroqNLUError(
        f"All models failed ({len(models_to_try)} tried):\n{error_summary}"
    ) from last_error
