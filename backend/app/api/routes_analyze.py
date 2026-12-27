from app.core.config import get_settings
from app.core.constants import SUPPORTED_LANGUAGES, normalize_language
from app.core.database import get_db
from app.schemas.analysis import (
    AnalysisMode,
    AnalysisRequest,
    AnalysisResponse,
    ChatRequest,
    ChatResponse,
    DetectionInfo,
    DetectLanguageRequest,
    FixRequest,
    FixResponse,
    VerificationResult,
    VerifyFixRequest,
)
from app.services.ai_base import AIError, AINotConfiguredError, AIRateLimitError
from app.services.analysis_service import execute_code_analysis, persist_analysis, verify_fixed_code
from app.services.gemini_provider import get_ai_provider
from app.services.language_detector import detect_language
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api", tags=["Analysis"])


def _resolve_detection(
    code: str,
    language: str | None,
    filename: str | None,
    use_ai_fallback: bool = True,
) -> tuple[str | None, DetectionInfo]:
    """Always run automatic language detection (with optional Gemini fallback); honor explicit override when valid."""
    raw_det = detect_language(code, filename)
    det = DetectionInfo(**raw_det.to_dict())

    if language and language.strip().lower() not in {"auto", "", "unknown"}:
        normalized = normalize_language(language, None)
        if not normalized:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Unsupported programming language '{language}'. "
                    f"Supported languages: {', '.join(SUPPORTED_LANGUAGES)}."
                ),
            )
        return normalized, det

    if use_ai_fallback and (not det.recognized or det.confidence < 55):
        provider = get_ai_provider()
        if provider.is_configured():
            try:
                ai_cls = provider.classify_language(code, filename)
                lang_guess = normalize_language(str(ai_cls.get("language") or ""), None)
                if lang_guess:
                    conf = int(max(45, min(95, int(ai_cls.get("confidence") or 70))))
                    det.language = lang_guess
                    det.display_name = lang_guess
                    det.recognized = True
                    det.confidence = conf
                    det.detection_method = "AI-Assisted Classification"
                    det.is_valid_source_code = True
                    det.reason = str(ai_cls.get("reason") or f"AI classified snippet as {lang_guess}.")
            except AIError:
                pass

    return (det.language if det.recognized else None), det


def _run_and_save(
    payload: AnalysisRequest,
    forced_mode: AnalysisMode | None,
    db: Session,
    include_ai: bool = True,
    require_ai: bool = False,
) -> AnalysisResponse:
    settings = get_settings()
    if len(payload.code.encode("utf-8")) > settings.max_code_size:
        raise HTTPException(
            status_code=413,
            detail=f"Source code exceeds maximum allowed size of {settings.max_code_size} bytes.",
        )

    if require_ai:
        provider = get_ai_provider()
        if not provider.is_configured():
            raise HTTPException(
                status_code=503,
                detail="AI Not Configured: Set GEMINI_API_KEY in backend/.env to run AI-powered analysis.",
            )

    resolved_lang, det = _resolve_detection(
        payload.code, payload.language, payload.filename, use_ai_fallback=include_ai
    )
    mode = forced_mode or payload.mode
    filename = payload.filename or (
        f"snippet{det.file_extension}" if det.file_extension else "untitled"
    )

    result = execute_code_analysis(
        code=payload.code,
        language=resolved_lang,
        mode=mode,
        filename=filename,
        description=payload.description,
        question=payload.question,
        include_static_analysis=payload.include_static_analysis,
        include_ai=include_ai,
        detection_override=det,
    )

    record = persist_analysis(
        db=db,
        result=result,
        filename=filename,
        mode=mode,
        source_code=payload.code,
        source_type="editor",
        store_source_code=payload.store_source_code,
    )

    return AnalysisResponse(
        id=record.id,
        filename=record.filename,
        language=record.language,
        analysis_mode=mode,
        source_type=record.source_type,
        repository_url=record.repository_url,
        created_at=record.created_at.isoformat(),
        source_stored=payload.store_source_code,
        source_code=payload.code if payload.store_source_code else None,
        result=result,
    )


@router.post("/detect-language", response_model=DetectionInfo)
def detect_language_endpoint(payload: DetectLanguageRequest):
    """Automatically detect programming language, confidence, frameworks, mixed languages, and conflicts."""
    raw = detect_language(payload.code, payload.filename)
    det = DetectionInfo(**raw.to_dict())

    if payload.use_ai_fallback and (not det.recognized or det.confidence < 60):
        provider = get_ai_provider()
        if provider.is_configured():
            try:
                ai_cls = provider.classify_language(payload.code, payload.filename)
                lang_guess = normalize_language(str(ai_cls.get("language") or ""), None)
                if lang_guess:
                    conf = int(max(40, min(95, int(ai_cls.get("confidence") or 65))))
                    det.language = lang_guess
                    det.display_name = lang_guess
                    det.recognized = True
                    det.confidence = conf
                    det.detection_method = "AI-Assisted Classification"
                    det.is_valid_source_code = True
                    det.reason = str(ai_cls.get("reason") or f"AI classified snippet as {lang_guess}.")
            except AIError:
                pass

    return det


@router.post("/analyze", response_model=AnalysisResponse)
def analyze_code(payload: AnalysisRequest, db: Session = Depends(get_db)):
    return _run_and_save(payload, forced_mode=None, db=db)


@router.post("/analyze/static", response_model=AnalysisResponse)
def analyze_static_only(payload: AnalysisRequest, db: Session = Depends(get_db)):
    return _run_and_save(payload, forced_mode=None, db=db, include_ai=False)


@router.post("/analyze/ai", response_model=AnalysisResponse)
def analyze_ai_endpoint(payload: AnalysisRequest, db: Session = Depends(get_db)):
    return _run_and_save(payload, forced_mode=None, db=db, include_ai=True, require_ai=True)


@router.post("/analyze/bugs", response_model=AnalysisResponse)
def analyze_bugs(payload: AnalysisRequest, db: Session = Depends(get_db)):
    return _run_and_save(payload, forced_mode="bugs", db=db)


@router.post("/analyze/security", response_model=AnalysisResponse)
def analyze_security(payload: AnalysisRequest, db: Session = Depends(get_db)):
    return _run_and_save(payload, forced_mode="security", db=db)


@router.post("/analyze/performance", response_model=AnalysisResponse)
def analyze_performance(payload: AnalysisRequest, db: Session = Depends(get_db)):
    return _run_and_save(payload, forced_mode="performance", db=db)


@router.post("/analyze/quality", response_model=AnalysisResponse)
def analyze_quality(payload: AnalysisRequest, db: Session = Depends(get_db)):
    return _run_and_save(payload, forced_mode="quality", db=db)


@router.post("/analyze/explain", response_model=AnalysisResponse)
def analyze_explain(payload: AnalysisRequest, db: Session = Depends(get_db)):
    return _run_and_save(payload, forced_mode="explain", db=db)


@router.post("/analyze/fix", response_model=AnalysisResponse)
def analyze_fix(payload: AnalysisRequest, db: Session = Depends(get_db)):
    return _run_and_save(payload, forced_mode="fix", db=db)


@router.post("/fix", response_model=FixResponse)
def generate_auto_fix(payload: FixRequest):
    """Generate complete corrected code targeting all or a specific detected issue."""
    settings = get_settings()
    if len(payload.code.encode("utf-8")) > settings.max_code_size:
        raise HTTPException(
            status_code=413,
            detail=f"Source code exceeds maximum allowed size of {settings.max_code_size} bytes.",
        )

    resolved_lang, det = _resolve_detection(
        payload.code, payload.language, payload.filename, use_ai_fallback=True
    )
    lang = resolved_lang or det.language

    provider = get_ai_provider()
    if not provider.is_configured():
        return FixResponse(
            language=lang,
            corrected_code=None,
            change_summary=[],
            ai_status="not_configured",
            ai_error="AI Not Configured: Set GEMINI_API_KEY in backend/.env to generate automatic code fixes.",
        )

    target_issues = payload.issues
    if payload.target_issue_id:
        filtered = [i for i in payload.issues if i.id == payload.target_issue_id]
        if filtered:
            target_issues = filtered

    try:
        raw = provider.generate_fix(
            code=payload.code,
            language=lang,
            issues=[i.model_dump() for i in target_issues],
            instructions=payload.instructions,
        )
        fixed = raw.get("corrected_code")
        summary = [str(x) for x in (raw.get("change_summary") or []) if x]
        cleaned_fixed = fixed if isinstance(fixed, str) and fixed.strip() else None

        issues_fixed_count = 0
        validation_status = None
        validation_summary = None
        if cleaned_fixed:
            try:
                ver = verify_fixed_code(
                    original_code=payload.code,
                    corrected_code=cleaned_fixed,
                    filename=payload.filename,
                    language=lang if lang != "Unknown" else None,
                    original_issues=target_issues or None,
                    use_ai=False,
                )
                issues_fixed_count = len(ver.fixed_issues)
                validation_status = ver.status
                validation_summary = ver.summary
            except Exception:
                validation_status = "not_validated"

        return FixResponse(
            language=lang,
            corrected_code=cleaned_fixed,
            change_summary=summary,
            issues_fixed_count=issues_fixed_count,
            validation_status=validation_status,
            validation_summary=validation_summary,
            ai_status="completed",
            ai_model=provider.model_name,
        )
    except AINotConfiguredError as exc:
        return FixResponse(language=lang, ai_status="not_configured", ai_error=str(exc))
    except AIRateLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc))
    except AIError as exc:
        return FixResponse(language=lang, ai_status="failed", ai_error=str(exc))


@router.post("/verify-fix", response_model=VerificationResult)
def verify_fix_endpoint(payload: VerifyFixRequest):
    """Re-detect language, re-run static/AI checks on corrected code, and compare findings."""
    settings = get_settings()
    if len(payload.corrected_code.encode("utf-8")) > settings.max_code_size:
        raise HTTPException(status_code=413, detail="Corrected code exceeds maximum allowed size.")
    return verify_fixed_code(
        original_code=payload.original_code,
        corrected_code=payload.corrected_code,
        filename=payload.filename,
        language=payload.language,
        original_issues=payload.original_issues or None,
        use_ai=payload.use_ai,
    )


@router.post("/chat", response_model=ChatResponse)
def contextual_chat(payload: ChatRequest):
    provider = get_ai_provider()
    if not provider.is_configured():
        raise HTTPException(
            status_code=503,
            detail="AI Not Configured: Set GEMINI_API_KEY in backend/.env to use the contextual AI assistant.",
        )
    try:
        reply = provider.chat(
            message=payload.message,
            code=payload.code,
            language=payload.language,
            analysis_summary=payload.analysis_summary,
            findings=payload.findings,
            history=payload.history,
        )
        return ChatResponse(
            reply=reply,
            model=provider.model_name,
            provider=provider.provider_name,
        )
    except AINotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except AIRateLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc))
    except AIError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
