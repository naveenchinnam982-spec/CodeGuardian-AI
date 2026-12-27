import json
from collections import Counter, defaultdict
from typing import Optional

from app.core.database import get_db
from app.models.analysis import Analysis, AnalysisFile
from app.schemas.analysis import (
    AnalysisResponse,
    AnalysisResult,
    CodeIssue,
    DashboardStats,
    HistoryListResponse,
)
from app.services.analysis_service import analysis_to_summary
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api", tags=["History & Dashboard"])


@router.get("/history", response_model=HistoryListResponse)
def list_history(
    search: Optional[str] = Query(default=None, max_length=200),
    language: Optional[str] = Query(default=None, max_length=32),
    severity: Optional[str] = Query(default=None, max_length=24),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    query = db.query(Analysis)
    if language and language.lower() != "all":
        query = query.filter(Analysis.language == language)
    if severity and severity.lower() != "all":
        query = query.filter(Analysis.risk_level == severity)
    if search and search.strip():
        like = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Analysis.filename.ilike(like),
                Analysis.summary.ilike(like),
                Analysis.language.ilike(like),
            )
        )

    total = query.count()
    rows = query.order_by(desc(Analysis.created_at)).offset(offset).limit(limit).all()
    return HistoryListResponse(
        items=[analysis_to_summary(r) for r in rows],
        total=total,
    )


@router.get("/history/{analysis_id}", response_model=AnalysisResponse)
def get_analysis_detail(analysis_id: str, db: Session = Depends(get_db)):
    record = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Analysis record not found.")

    parsed_result = AnalysisResult(**json.loads(record.results_json))
    source_code = next((f.source_code for f in record.files if f.source_code), None)
    return AnalysisResponse(
        id=record.id,
        filename=record.filename,
        language=record.language,
        analysis_mode=record.analysis_mode,
        source_type=record.source_type,
        repository_url=record.repository_url,
        created_at=record.created_at.isoformat() if record.created_at else "",
        source_stored=source_code is not None,
        source_code=source_code,
        result=parsed_result,
    )


@router.delete("/history/{analysis_id}/source")
def delete_stored_source_code(analysis_id: str, db: Session = Depends(get_db)):
    record = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Analysis record not found.")
    updated = (
        db.query(AnalysisFile)
        .filter(AnalysisFile.analysis_id == analysis_id)
        .update({"source_code": None})
    )
    db.commit()
    return {"deleted_source": True, "files_updated": updated}


@router.delete("/history/{analysis_id}")
def delete_analysis(analysis_id: str, db: Session = Depends(get_db)):
    record = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Analysis record not found.")
    db.delete(record)
    db.commit()
    return {"deleted": True, "id": analysis_id}


@router.delete("/history")
def delete_all_history(confirm: bool = Query(default=False), db: Session = Depends(get_db)):
    if not confirm:
        raise HTTPException(
            status_code=400,
            detail="Please pass ?confirm=true to delete all analysis history.",
        )
    count = db.query(Analysis).count()
    db.query(AnalysisFile).delete()
    db.query(Analysis).delete()
    db.commit()
    return {"deleted_all": True, "deleted_count": count}


@router.get("/dashboard/stats", response_model=DashboardStats)
def get_dashboard_stats(db: Session = Depends(get_db)):
    records = db.query(Analysis).order_by(desc(Analysis.created_at)).all()
    if not records:
        return DashboardStats(
            total_analyses=0,
            total_bugs=0,
            total_security_issues=0,
            critical_security_issues=0,
            average_quality_score=None,
            language_distribution=[],
            severity_distribution=[],
            activity_timeline=[],
            recent_analyses=[],
            latest_security_findings=[],
        )

    total_analyses = len(records)
    total_bugs = sum(r.bugs_count for r in records)
    total_security = sum(r.security_count for r in records)
    critical_security = sum(r.critical_security_count for r in records)
    avg_score = round(sum(r.quality_score for r in records) / total_analyses, 1)

    lang_counts = Counter(r.language for r in records)
    language_dist = [
        {"name": lang, "count": count}
        for lang, count in lang_counts.most_common()
    ]

    sev_counts: Counter = Counter()
    activity_by_day = defaultdict(lambda: {"analyses": 0, "issues": 0})
    latest_sec_findings: list[CodeIssue] = []

    for r in records:
        day_key = r.created_at.strftime("%Y-%m-%d") if r.created_at else "unknown"
        activity_by_day[day_key]["analyses"] += 1
        activity_by_day[day_key]["issues"] += r.total_issues

        try:
            data = json.loads(r.results_json)
            for cat_key in ("syntax_errors", "bugs", "security_issues", "performance_issues", "quality_issues", "suggestions"):
                for item in data.get(cat_key) or []:
                    sev = item.get("severity")
                    if sev:
                        sev_counts[sev] += 1
            if len(latest_sec_findings) < 12:
                for item in data.get("security_issues") or []:
                    if len(latest_sec_findings) >= 12:
                        break
                    issue_copy = dict(item)
                    issue_copy["file_path"] = issue_copy.get("file_path") or r.filename
                    latest_sec_findings.append(CodeIssue(**issue_copy))
        except Exception:
            continue

    severity_order = ["Critical", "High", "Medium", "Low", "Informational"]
    severity_dist = [
        {"name": sev, "count": sev_counts.get(sev, 0)}
        for sev in severity_order
        if sev_counts.get(sev, 0) > 0
    ]

    timeline = [
        {"date": day, "analyses": vals["analyses"], "issues": vals["issues"]}
        for day, vals in sorted(activity_by_day.items())[-14:]
    ]

    return DashboardStats(
        total_analyses=total_analyses,
        total_bugs=total_bugs,
        total_security_issues=total_security,
        critical_security_issues=critical_security,
        average_quality_score=avg_score,
        language_distribution=language_dist,
        severity_distribution=severity_dist,
        activity_timeline=timeline,
        recent_analyses=[analysis_to_summary(r) for r in records[:8]],
        latest_security_findings=latest_sec_findings,
    )
