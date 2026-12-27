import json
import re
from typing import Tuple

from app.core.database import get_db
from app.models.analysis import Analysis
from app.schemas.analysis import AnalysisResult, ReportRequest
from app.services.report_service import generate_markdown_report, generate_pdf_report
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/reports", tags=["Reports"])


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name or "analysis")
    return cleaned.strip("._")[:60] or "analysis"


def _resolve_report_data(payload: ReportRequest, db: Session) -> Tuple[AnalysisResult, str, str, str | None, str | None]:
    if payload.analysis_id:
        record = db.query(Analysis).filter(Analysis.id == payload.analysis_id).first()
        if not record:
            raise HTTPException(status_code=404, detail="Analysis record not found for report export.")
        res = AnalysisResult(**json.loads(record.results_json))
        return (
            res,
            record.filename,
            record.analysis_mode,
            record.repository_url,
            record.created_at.isoformat() if record.created_at else None,
        )
    if payload.result:
        return (
            payload.result,
            payload.filename or "untitled",
            payload.analysis_mode or "complete",
            payload.repository_url,
            None,
        )
    raise HTTPException(status_code=400, detail="Provide either 'analysis_id' or 'result' to generate a report.")


@router.post("/json")
def export_json_report(payload: ReportRequest, db: Session = Depends(get_db)):
    result, filename, mode, repo_url, created_at = _resolve_report_data(payload, db)
    doc = {
        "application": "CodeGuardian AI",
        "filename": filename,
        "analysis_mode": mode,
        "repository_url": repo_url,
        "created_at": created_at,
        "report": result.model_dump(),
    }
    safe = _safe_filename(filename)
    return Response(
        content=json.dumps(doc, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="codeguardian-{safe}.json"'},
    )


@router.post("/markdown")
def export_markdown_report(payload: ReportRequest, db: Session = Depends(get_db)):
    result, filename, mode, repo_url, created_at = _resolve_report_data(payload, db)
    md = generate_markdown_report(
        result=result,
        filename=filename,
        analysis_mode=mode,
        repository_url=repo_url,
        created_at=created_at,
    )
    safe = _safe_filename(filename)
    return Response(
        content=md,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="codeguardian-{safe}.md"'},
    )


@router.post("/pdf")
def export_pdf_report(payload: ReportRequest, db: Session = Depends(get_db)):
    result, filename, mode, repo_url, created_at = _resolve_report_data(payload, db)
    pdf_bytes = generate_pdf_report(
        result=result,
        filename=filename,
        analysis_mode=mode,
        repository_url=repo_url,
        created_at=created_at,
    )
    safe = _safe_filename(filename)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="codeguardian-{safe}.pdf"'},
    )
