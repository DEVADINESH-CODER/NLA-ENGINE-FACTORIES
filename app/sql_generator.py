from __future__ import annotations

from typing import Tuple

from app.nlu.schemas import Intent

SqlResult = Tuple[str, list]


def _scope_plants(where: str, params: list, allowed_plant_ids: list[int] | None) -> tuple[str, list]:
    if allowed_plant_ids is None:
        return where, list(params)
    idx = len(params) + 1
    new_params = list(params) + [allowed_plant_ids]
    return f"({where}) AND pl.plant_id = ANY(${idx}::int[])", new_params


def _build_filters(intent: Intent, date_col: str, shift_alias: str | None = "s", line_alias: str = "pl") -> tuple[str, list]:
    filters: list[str] = []
    params: list = []

    if intent.line_number is not None:
        filters.append(f"{line_alias}.line_id = ${len(params) + 1}")
        params.append(intent.line_number)

    if intent.shift and shift_alias is not None:
        filters.append(f"{shift_alias}.shift_name = ${len(params) + 1}")
        params.append(intent.shift)

    if intent.start_date:
        filters.append(f"{date_col} >= ${len(params) + 1}")
        params.append(intent.start_date)

    if intent.end_date:
        filters.append(f"{date_col} <= ${len(params) + 1}")
        params.append(intent.end_date)

    where_clause = " AND ".join(filters) if filters else "TRUE"
    return where_clause, params


def _defect_count(intent: Intent, allowed_plant_ids: list[int] | None) -> SqlResult:
    where, params = _build_filters(intent, date_col="plogs.production_date")
    where, params = _scope_plants(where, params, allowed_plant_ids)
    sql = f"""
    SELECT pl.line_id, pl.line_name, SUM(dl.defect_count) AS total_defects
    FROM defect_logs dl
    JOIN production_logs plogs ON plogs.log_id = dl.log_id
    JOIN machines m ON m.machine_id = plogs.machine_id
    JOIN production_lines pl ON pl.line_id = m.line_id
    LEFT JOIN shifts s ON s.shift_id = plogs.shift_id
    WHERE {where}
    GROUP BY pl.line_id, pl.line_name
    ORDER BY pl.line_id;
    """
    return sql, params


def _defect_list(intent: Intent, allowed_plant_ids: list[int] | None) -> SqlResult:
    where, params = _build_filters(intent, date_col="plogs.production_date")
    where, params = _scope_plants(where, params, allowed_plant_ids)
    sql = f"""
    SELECT pl.line_id, pl.line_name, dl.defect_type, dl.defect_count, plogs.production_date, s.shift_name
    FROM defect_logs dl
    JOIN production_logs plogs ON plogs.log_id = dl.log_id
    JOIN machines m ON m.machine_id = plogs.machine_id
    JOIN production_lines pl ON pl.line_id = m.line_id
    LEFT JOIN shifts s ON s.shift_id = plogs.shift_id
    WHERE {where}
    ORDER BY plogs.production_date DESC, pl.line_id;
    """
    return sql, params


def _production_total(intent: Intent, allowed_plant_ids: list[int] | None) -> SqlResult:
    where, params = _build_filters(intent, date_col="plogs.production_date")
    where, params = _scope_plants(where, params, allowed_plant_ids)
    sql = f"""
    SELECT pl.line_id, pl.line_name, SUM(plogs.units_produced) AS total_units
    FROM production_logs plogs
    JOIN machines m ON m.machine_id = plogs.machine_id
    JOIN production_lines pl ON pl.line_id = m.line_id
    LEFT JOIN shifts s ON s.shift_id = plogs.shift_id
    WHERE {where}
    GROUP BY pl.line_id, pl.line_name
    ORDER BY pl.line_id;
    """
    return sql, params


def _downtime_minutes(intent: Intent, allowed_plant_ids: list[int] | None) -> SqlResult:
    # Downtime logs don't have shift_id, so disable shift filtering
    where, params = _build_filters(intent, date_col="d.start_time::date", shift_alias=None)
    where, params = _scope_plants(where, params, allowed_plant_ids)
    sql = f"""
    SELECT pl.line_id, pl.line_name, SUM(EXTRACT(EPOCH FROM (d.end_time - d.start_time)) / 60.0) AS downtime_minutes
    FROM downtime_logs d
    JOIN machines m ON m.machine_id = d.machine_id
    JOIN production_lines pl ON pl.line_id = m.line_id
    WHERE {where} AND d.end_time > d.start_time
    GROUP BY pl.line_id, pl.line_name
    ORDER BY downtime_minutes DESC;
    """
    return sql, params


def _maintenance_events(intent: Intent, allowed_plant_ids: list[int] | None) -> SqlResult:
    # Maintenance logs don't have shift_id, so disable shift filtering
    where, params = _build_filters(intent, date_col="m.maintenance_date", shift_alias=None)
    where, params = _scope_plants(where, params, allowed_plant_ids)
    sql = f"""
    SELECT pl.line_id, pl.line_name, m.maintenance_date, m.description, m.technician
    FROM maintenance_logs m
    JOIN machines ma ON ma.machine_id = m.machine_id
    JOIN production_lines pl ON pl.line_id = ma.line_id
    WHERE {where}
    ORDER BY m.maintenance_date DESC;
    """
    return sql, params


def _maintenance_count(intent: Intent, allowed_plant_ids: list[int] | None) -> SqlResult:
    # Maintenance logs don't have shift_id, so disable shift filtering
    where, params = _build_filters(intent, date_col="m.maintenance_date", shift_alias=None)
    where, params = _scope_plants(where, params, allowed_plant_ids)
    sql = f"""
    SELECT pl.line_id, pl.line_name, COUNT(*) AS maintenance_count
    FROM maintenance_logs m
    JOIN machines ma ON ma.machine_id = m.machine_id
    JOIN production_lines pl ON pl.line_id = ma.line_id
    WHERE {where}
    GROUP BY pl.line_id, pl.line_name
    ORDER BY maintenance_count DESC;
    """
    return sql, params


def _maintenance_list(intent: Intent, allowed_plant_ids: list[int] | None) -> SqlResult:
    # Maintenance logs don't have shift_id, so disable shift filtering
    where, params = _build_filters(intent, date_col="m.maintenance_date", shift_alias=None)
    where, params = _scope_plants(where, params, allowed_plant_ids)
    sql = f"""
    SELECT pl.line_id, pl.line_name, m.maintenance_date, m.description, m.technician, ma.machine_id
    FROM maintenance_logs m
    JOIN machines ma ON ma.machine_id = m.machine_id
    JOIN production_lines pl ON pl.line_id = ma.line_id
    WHERE {where}
    ORDER BY m.maintenance_date DESC;
    """
    return sql, params


def _production_list(intent: Intent, allowed_plant_ids: list[int] | None) -> SqlResult:
    where, params = _build_filters(intent, date_col="plogs.production_date")
    where, params = _scope_plants(where, params, allowed_plant_ids)
    sql = f"""
    SELECT pl.line_id, pl.line_name, plogs.production_date, plogs.units_produced, s.shift_name, ma.machine_id
    FROM production_logs plogs
    JOIN machines ma ON ma.machine_id = plogs.machine_id
    JOIN production_lines pl ON pl.line_id = ma.line_id
    LEFT JOIN shifts s ON s.shift_id = plogs.shift_id
    WHERE {where}
    ORDER BY plogs.production_date DESC;
    """
    return sql, params


def _downtime_list(intent: Intent, allowed_plant_ids: list[int] | None) -> SqlResult:
    # Downtime logs don't have shift_id, so disable shift filtering
    where, params = _build_filters(intent, date_col="d.start_time::date", shift_alias=None)
    where, params = _scope_plants(where, params, allowed_plant_ids)
    sql = f"""
    SELECT pl.line_id, pl.line_name, d.start_time, d.end_time, 
           EXTRACT(EPOCH FROM (d.end_time - d.start_time)) / 60.0 AS downtime_minutes, 
           d.reason, ma.machine_id
    FROM downtime_logs d
    JOIN machines ma ON ma.machine_id = d.machine_id
    JOIN production_lines pl ON pl.line_id = ma.line_id
    WHERE {where} AND d.end_time > d.start_time
    ORDER BY d.start_time DESC;
    """
    return sql, params


INTENT_TO_BUILDER = {
    "defect_count": _defect_count,
    "defect_list": _defect_list,
    "production_total": _production_total,
    "production_list": _production_list,
    "downtime_minutes": _downtime_minutes,
    "downtime_list": _downtime_list,
    "maintenance_count": _maintenance_count,
    "maintenance_list": _maintenance_list,
}


def build_sql(intent: Intent, *, allowed_plant_ids: list[int] | None = None) -> SqlResult:
    """Return SQL and parameter list for a validated intent."""

    builder = INTENT_TO_BUILDER.get(intent.intent)
    if not builder:
        raise ValueError(f"Unsupported intent: {intent.intent}")

    return builder(intent, allowed_plant_ids)
