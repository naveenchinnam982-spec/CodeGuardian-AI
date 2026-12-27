import os

from app.analyzers.runner import compute_score_and_risk
from app.core.config import get_settings
from app.core.constants import SUPPORTED_LANGUAGES, normalize_language
from app.core.database import get_db
from app.schemas.analysis import (
    FileAnalysisOutcome,
    RepoAnalyzeResponse,
    ZipAnalyzeRequest,
    ZipUploadResponse,
)
from app.security.zip_handler import (
    ZipSecurityError,
    cleanup_zip_session,
    read_extracted_file,
    validate_and_extract_zip,
)
from app.services.analysis_service import execute_code_analysis, persist_analysis
from app.services.language_detector import detect_language
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api", tags=["Uploads"])


async def _handle_single_upload(file: UploadFile):
    settings = get_settings()
    filename = os.path.basename(file.filename or "untitled")
    raw = await file.read(settings.max_upload_size_bytes + 1)
    if len(raw) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(raw) > settings.max_code_size:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed source size of {settings.max_code_size} bytes.",
        )

    try:
        content = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="File must be UTF-8 encoded source code.")

    det = detect_language(content, filename)
    if not det.recognized:
        ext_lang = normalize_language(None, filename)
        if not ext_lang:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Language not recognized for '{filename}'. "
                    f"Supported languages: {', '.join(SUPPORTED_LANGUAGES)}."
                ),
            )

    return {
        "filename": filename,
        "language": det.language,
        "size_bytes": len(raw),
        "content": content,
        "detection": det.to_dict(),
    }


@router.post("/upload")
async def upload_file_alias(file: UploadFile = File(...)):
    return await _handle_single_upload(file)


@router.post("/upload/file")
async def upload_single_file(file: UploadFile = File(...)):
    return await _handle_single_upload(file)


@router.post("/upload/zip", response_model=ZipUploadResponse)
async def upload_zip_archive(file: UploadFile = File(...)):
    settings = get_settings()
    filename = os.path.basename(file.filename or "project.zip")
    if not filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Only .zip archive files are accepted.")

    raw = await file.read(settings.max_upload_size_bytes + 1)
    if len(raw) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"ZIP archive exceeds maximum size of {settings.max_upload_size_mb} MB.",
        )

    try:
        session = validate_and_extract_zip(raw, filename)
    except ZipSecurityError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return ZipUploadResponse(
        upload_id=session.upload_id,
        archive_name=session.archive_name,
        files=session.files,
        skipped_count=session.skipped_count,
        total_extracted_bytes=session.total_extracted_bytes,
    )


@router.post("/upload/zip/analyze", response_model=RepoAnalyzeResponse)
def analyze_zip_files(payload: ZipAnalyzeRequest, db: Session = Depends(get_db)):
    outcomes: list[FileAnalysisOutcome] = []
    combined_issues = []
    scores = []

    try:
        for rel_path in payload.files:
            try:
                code, lang = read_extracted_file(payload.upload_id, rel_path)
            except KeyError as exc:
                outcomes.append(FileAnalysisOutcome(file_path=rel_path, language="Unknown", error=str(exc)))
                continue
            except ZipSecurityError as exc:
                raise HTTPException(status_code=400, detail=str(exc))

            result = execute_code_analysis(
                code=code,
                language=lang,
                mode=payload.mode,
                filename=rel_path,
            )
            record = persist_analysis(
                db=db,
                result=result,
                filename=rel_path,
                mode=payload.mode,
                source_code=code,
                source_type="zip",
                store_source_code=payload.store_source_code,
            )
            outcomes.append(
                FileAnalysisOutcome(
                    file_path=rel_path,
                    language=lang,
                    analysis_id=record.id,
                    result=result,
                )
            )
            scores.append(result.quality_score)
            combined_issues.extend(
                result.syntax_errors + result.bugs + result.security_issues + result.performance_issues + result.quality_issues
            )
    finally:
        # Clean up temporary extracted archive promptly after analysis
        cleanup_zip_session(payload.upload_id)

    analyzed_count = sum(1 for o in outcomes if o.result is not None)
    if analyzed_count == 0:
        raise HTTPException(status_code=400, detail="No valid files could be analyzed from the ZIP session.")

    _, overall_risk = compute_score_and_risk(combined_issues)
    avg_score = round(sum(scores) / len(scores), 1) if scores else None
    primary_id = next((o.analysis_id for o in outcomes if o.analysis_id), "")

    return RepoAnalyzeResponse(
        repository_url="local-zip-archive",
        full_name="Uploaded ZIP Archive",
        default_branch="local",
        files_analyzed=analyzed_count,
        total_issues=len(combined_issues),
        average_quality_score=avg_score,
        risk_level=overall_risk,
        summary=(
            f"Analyzed {analyzed_count} file(s) from the uploaded ZIP archive. "
            f"Detected {len(combined_issues)} finding(s) with average quality score {avg_score}."
        ),
        file_results=outcomes,
        analysis_id=primary_id,
    )


@router.delete("/upload/zip/{upload_id}")
def delete_zip_session(upload_id: str):
    cleanup_zip_session(upload_id)
    return {"deleted": True, "upload_id": upload_id}
