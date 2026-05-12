from __future__ import annotations

import re
from datetime import datetime, timezone
from fpdf import FPDF


def _ascii_safe(s: str, max_len: int) -> str:
    t = str(s) if s is not None else ""
    t = t.replace("\r", " ").replace("\n", " ")
    t = re.sub(r"[^\x20-\x7E]", "?", t)
    return t[:max_len] if len(t) > max_len else t


def build_results_pdf(*, title: str, subtitle: str | None, columns: list[str], rows: list[dict]) -> bytes:
    """Landscape A4 table; ASCII-safe cells for core PDF fonts."""
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_margins(12, 12, 12)
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 8, _ascii_safe(title, 200), ln=1)
    pdf.set_font("Helvetica", "", 10)
    when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    pdf.cell(0, 6, _ascii_safe(f"Generated {when}", 120), ln=1)
    if subtitle:
        pdf.cell(0, 6, _ascii_safe(subtitle, 240), ln=1)
    pdf.ln(2)

    usable = 270.0
    ncols = max(1, len(columns))
    col_w = min(45.0, usable / ncols)
    row_h = 6

    pdf.set_font("Helvetica", "B", 8)
    x0 = pdf.get_x()
    y0 = pdf.get_y()
    x = x0
    for col in columns:
        pdf.rect(x, y0, col_w, row_h)
        pdf.set_xy(x + 0.5, y0 + 1)
        pdf.multi_cell(col_w - 1, 3.5, _ascii_safe(col.replace("_", " "), 80), border=0)
        x += col_w
    pdf.set_y(y0 + row_h)

    pdf.set_font("Helvetica", "", 7)
    for row in rows:
        if pdf.get_y() > 185:
            pdf.add_page()
            y0 = pdf.get_y()
        y0 = pdf.get_y()
        x = x0
        for col in columns:
            val = row.get(col)
            if val is None:
                cell = ""
            elif isinstance(val, (int, float)):
                cell = str(val)
            else:
                cell = str(val)
            pdf.rect(x, y0, col_w, row_h)
            pdf.set_xy(x + 0.5, y0 + 1)
            pdf.multi_cell(col_w - 1, 3.2, _ascii_safe(cell, 500), border=0)
            x += col_w
        pdf.set_y(y0 + row_h)

    raw = pdf.output()
    return bytes(raw) if not isinstance(raw, bytes) else raw
