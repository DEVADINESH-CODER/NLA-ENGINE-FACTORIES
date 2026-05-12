"""Generate human-readable interpretations and smart follow-up suggestions."""

from __future__ import annotations

from datetime import date
from typing import Any

from app.nlu.schemas import Intent


def generate_interpretation(intent: Intent) -> str:
    """Convert structured intent back to natural language interpretation."""
    
    # Map intent to action phrase
    action_map = {
        "defect_count": "Count total defects",
        "defect_list": "Show defect records",
        "production_total": "Calculate total production",
        "production_list": "Show production records",
        "downtime_minutes": "Calculate total downtime minutes",
        "downtime_list": "Show downtime events",
        "maintenance_count": "Count maintenance activities",
        "maintenance_list": "Show maintenance records",
    }
    
    parts = [action_map.get(intent.intent, "Query")]
    
    # Add line filter
    if intent.line_number:
        parts.append(f"for Line {intent.line_number}")
    
    # Add shift filter (only for categories that support it)
    category = intent.intent.split("_")[0]
    if intent.shift:
        if category in ["defect", "production"]:
            parts.append(f"during Shift {intent.shift}")
        # Note: downtime and maintenance don't have shift data, so shift filter is ignored
    
    # Add date range
    if intent.start_date and intent.end_date:
        if intent.start_date == intent.end_date:
            parts.append(f"on {intent.start_date}")
        else:
            parts.append(f"from {intent.start_date} to {intent.end_date}")
    elif intent.start_date:
        parts.append(f"from {intent.start_date} onwards")
    elif intent.end_date:
        parts.append(f"up to {intent.end_date}")
    
    # Add limit
    if intent.limit and "_list" in intent.intent:
        parts.append(f"(limited to {intent.limit} records)")
    
    return " ".join(parts)


def generate_suggestions(
    intent: Intent,
    result_count: int,
    *,
    allowed_line_ids: list[int],
    plant_scoped: bool,
) -> list[dict[str, Any]]:
    """Generate follow-up suggestions only using lines the user may query."""
    
    suggestions = []
    
    # Get base query phrase for building complete suggestions
    category = intent.intent.split("_")[0]  # defect, production, downtime, maintenance
    is_aggregate = "_count" in intent.intent or "_total" in intent.intent or "_minutes" in intent.intent
    
    # Base query templates
    if is_aggregate:
        query_templates = {
            "defect": "defect count",
            "production": "production total",
            "downtime": "downtime minutes",
            "maintenance": "maintenance count"
        }
    else:
        query_templates = {
            "defect": "defects",
            "production": "production",
            "downtime": "downtime",
            "maintenance": "maintenance"
        }
    
    base_query = query_templates.get(category, category)
    verb = "How many" if is_aggregate else "Show"

    # Helper to build contextual query
    def build_query(refinement: str) -> str:
        parts = []
        if is_aggregate:
            parts.append(f"How many {base_query}")
        else:
            parts.append(f"Show {base_query}")
        
        # Preserve existing filters
        if intent.line_number and "line" not in refinement.lower():
            parts.append(f"on line {intent.line_number}")
        # Only include shift for categories that support it (defect/production have shift_id)
        if intent.shift and "shift" not in refinement.lower() and category in ["defect", "production"]:
            parts.append(f"shift {intent.shift}")
        if (intent.start_date or intent.end_date) and not any(x in refinement.lower() for x in ["today", "week", "month", "period", "time"]):
            if intent.start_date and intent.end_date and intent.start_date == intent.end_date:
                parts.append(f"on {intent.start_date}")
            elif intent.start_date and intent.end_date:
                parts.append(f"from {intent.start_date} to {intent.end_date}")
        
        # Add the new refinement
        parts.append(refinement)
        
        return " ".join(parts)
    
    # Suggest line-specific queries if no line specified and results exist (only lines in scope)
    if intent.line_number is None and result_count > 0 and allowed_line_ids:
        pick = allowed_line_ids[:3]
        if pick:
            suggestions.append({
                "type": "refine",
                "message": "Try filtering by line you can access",
                "examples": [build_query(f"on line {lid}") for lid in pick],
            })
    
    # Suggest date filtering if no dates and results are large
    if intent.start_date is None and intent.end_date is None:
        if result_count > 20:
            suggestions.append({
                "type": "refine",
                "message": "Narrow down by time period",
                "examples": [
                    build_query("today"),
                    build_query("this week"),
                    build_query("this month")
                ]
            })
        elif result_count == 0:
            if plant_scoped and allowed_line_ids:
                ex = [build_query(f"on line {lid}") for lid in allowed_line_ids[:3]]
                ex.append(build_query("this week"))
                suggestions.append({
                    "type": "explore",
                    "message": "No results found. Try:",
                    "examples": ex[:3],
                })
            elif not plant_scoped:
                suggestions.append({
                    "type": "explore",
                    "message": "No results found. Try:",
                    "examples": [
                        f"Show all {category}s",
                        f"{verb} {base_query} for any period",
                        f"List {category}s without filters",
                    ],
                })
            else:
                suggestions.append({
                    "type": "explore",
                    "message": "No results found. Try a different time range.",
                    "examples": [
                        build_query("this week"),
                        build_query("this month"),
                        build_query("today"),
                    ],
                })
    
    # Suggest aggregate vs detail toggle
    if "_list" in intent.intent and result_count > 10:
        suggestions.append({
            "type": "aggregate",
            "message": "Too many details? Get summary instead",
            "examples": [
                build_query("").replace("Show", "How many"),
                f"Total {category} count",
                f"Sum up {category}s"
            ]
        })
    elif "_count" in intent.intent or "_total" in intent.intent or "_minutes" in intent.intent:
        if result_count > 0:
            suggestions.append({
                "type": "detail",
                "message": "Want to see individual records?",
                "examples": [
                    build_query("").replace("How many", "Show").replace(f"{category} count", f"{category}s").replace(f"{category} total", f"{category}").replace(f"{category} minutes", f"{category}"),
                    f"List each {category}",
                    f"Show {category} details"
                ]
            })
    
    # Suggest shift filtering if not specified (only for defect/production which have shift data)
    if intent.shift is None and result_count > 0 and category in ["defect", "production"]:
        suggestions.append({
            "type": "refine",
            "message": "Filter by shift",
            "examples": [
                build_query("shift A"),
                build_query("shift B"),
                build_query("shift C")
            ]
        })
    
    # Suggest exploration if results are empty but query was specific
    if result_count == 0 and (intent.line_number or intent.start_date):
        if plant_scoped and allowed_line_ids:
            alts = [lid for lid in allowed_line_ids if intent.line_number is None or lid != intent.line_number][:3]
            examples = [build_query(f"on line {lid}") for lid in alts]
            if not examples:
                examples = [build_query("this week"), build_query("this month")]
            suggestions.append({
                "type": "explore",
                "message": "No matches. Try another line or time range in your plants:",
                "examples": examples[:3],
            })
        else:
            suggestions.append({
                "type": "explore",
                "message": "No matches. Broaden your search:",
                "examples": [
                    f"{verb} {base_query} on all lines",
                    f"{verb} {base_query} for any time",
                    f"{verb} {base_query} without filters",
                ],
            })
    
    # Suggest related queries
    if result_count > 0:
        related_categories = {
            "defect": ["production", "maintenance"],
            "production": ["defect", "downtime"],
            "downtime": ["maintenance", "production"],
            "maintenance": ["downtime", "defect"]
        }
        
        if category in related_categories:
            related = related_categories[category]
            # Build related queries with same filters
            context_parts = []
            if intent.line_number:
                context_parts.append(f"on line {intent.line_number}")
            if intent.shift:
                context_parts.append(f"shift {intent.shift}")
            if intent.start_date and intent.end_date:
                if intent.start_date == intent.end_date:
                    context_parts.append(f"on {intent.start_date}")
                else:
                    context_parts.append(f"from {intent.start_date} to {intent.end_date}")
            
            context = " ".join(context_parts)
            suggestions.append({
                "type": "related",
                "message": f"Explore related data",
                "examples": [
                    f"Show {related[0]} {context}".strip(),
                    f"Show {related[1]} {context}".strip(),
                    f"Compare {category} and {related[0]}"
                ]
            })
    
    # Limit to top 3 most relevant suggestions
    return suggestions[:3]


def assess_query_quality(intent: Intent, result_count: int) -> dict[str, Any]:
    """Assess if query is too vague, too specific, or well-balanced."""
    
    specificity_score = 0
    
    # Add points for each filter
    if intent.line_number:
        specificity_score += 1
    if intent.shift:
        specificity_score += 1
    if intent.start_date or intent.end_date:
        specificity_score += 1
    
    assessment = {
        "specificity": "balanced",
        "message": None
    }
    
    # Too vague: no filters and many results
    if specificity_score == 0 and result_count > 50:
        assessment["specificity"] = "too_vague"
        assessment["message"] = "Your query is quite broad. Consider adding filters like line number, date range, or shift for more focused results."
    
    # Too specific: all filters but no results
    elif specificity_score >= 2 and result_count == 0:
        assessment["specificity"] = "too_specific"
        assessment["message"] = "No matches found. Try removing some filters to see broader results."
    
    # Well balanced
    elif result_count > 0 and result_count <= 50:
        assessment["specificity"] = "balanced"
        assessment["message"] = "Query looks good! Results are focused and manageable."
    
    return assessment
