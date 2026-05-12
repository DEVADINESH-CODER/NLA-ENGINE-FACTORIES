from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response

from app.api.schemas import ExportPdfBody
from app.auth.deps import require_roles
from app.auth.principal import Principal
from app.services.pdf_export import build_results_pdf

router = APIRouter(prefix="/api/export", tags=["export"])


@router.post("/pdf")
async def export_pdf(
    body: ExportPdfBody,
    _principal: Annotated[Principal, Depends(require_roles("admin", "manager"))],
) -> Response:
    cols = body.columns
    for i, row in enumerate(body.rows):
        if not isinstance(row, dict):
            raise HTTPException(status_code=400, detail=f"rows[{i}] must be an object")
    normalized: list[dict] = []
    for row in body.rows:
        normalized.append({c: row.get(c) for c in cols})
    try:
        pdf_bytes = build_results_pdf(
            title=body.title,
            subtitle=body.subtitle,
            columns=cols,
            rows=normalized,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Could not build PDF") from exc
    filename = "factory-ai-report.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
