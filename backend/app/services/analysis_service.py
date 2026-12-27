import hashlib
import logging
from typing import Any, Dict, List, Optional

from app.analyzers.runner import compute_score_and_risk, deduplicate_issues, run_static_analysis
from app.models.analysis import Analysis, AnalysisFile
from app.schemas.analysis import (
    AnalysisMode,
    AnalysisResult,
    CodeIssue,
    DetectionInfo,
    ExplanationResult,
    VerificationResult,
)
from app.services.ai_base import AIError, AINotConfiguredError, AIProvider
from app.services.gemini_provider import get_ai_provider
from app.services.language_detector import detect_language
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

VALID_CATEGORIES = {"Syntax Error", "Bug", "Security", "Performance", "Code Quality", "Suggestion"}
VALID_SEVERITIES = {"Critical", "High", "Medium", "Low", "Informational"}
VALID_CONFIDENCES = {"High", "Medium", "Low"}
VALID_VERIFICATIONS = {"Confirmed static analysis", "AI identified", "Informational suggestion"}
VALID_RISKS = {"Critical", "High", "Medium", "Low", "Minimal", "Unknown"}


def _coerce_issue(raw: Any, default_category: str, idx: int) -> Optional[CodeIssue]:
    if not isinstance(raw, dict):
        return None
    title = str(raw.get("title") or "").strip()
    description = str(raw.get("description") or "").strip()
    if not title or not description:
        return None

    category = raw.get("category") if raw.get("category") in VALID_CATEGORIES else default_category
    severity = raw.get("severity") if raw.get("severity") in VALID_SEVERITIES else "Medium"
    confidence = raw.get("confidence") if raw.get("confidence") in VALID_CONFIDENCES else "Medium"
    verification = raw.get("verification")
    if verification not in VALID_VERIFICATIONS:
        verification = "Informational suggestion" if category == "Suggestion" else "AI identified"

    line_no = raw.get("line_number")
    if not isinstance(line_no, int) or line_no < 1:
        line_no = None

    return CodeIssue(
        id=str(raw.get("id") or f"ERR-{idx:03d}")[:64],
        title=title[:200],
        category=category,
        severity=severity,
        line_number=line_no,
        tool="Gemini AI",
        description=description,
        reason=str(raw["reason"]) if raw.get("reason") else None,
        impact=str(raw.get("impact") or "Potential impact identified by AI; review manually."),
        recommendation=str(raw.get("recommendation") or raw.get("suggestion") or "Review the flagged code."),
        code_example=str(raw["code_example"]) if raw.get("code_example") else None,
        reference_url=str(raw["reference_url"]) if raw.get("reference_url") else None,
        confidence=confidence,
        verification=verification,
    )


def _coerce_explanation(raw: Any) -> Optional[ExplanationResult]:
    if not isinstance(raw, dict) or not raw.get("overview"):
        return None
    sections = []
    for sec in raw.get("line_by_line") or []:
        if isinstance(sec, dict) and sec.get("explanation"):
            sections.append(
                {
                    "title": str(sec.get("title") or "Code section"),
                    "line_range": str(sec["line_range"]) if sec.get("line_range") else None,
                    "explanation": str(sec["explanation"]),
                }
            )
    try:
        return ExplanationResult(
            overview=str(raw["overview"]),
            time_complexity=str(raw["time_complexity"]) if raw.get("time_complexity") else None,
            space_complexity=str(raw["space_complexity"]) if raw.get("space_complexity") else None,
            key_concepts=[str(x) for x in (raw.get("key_concepts") or []) if x],
            line_by_line=sections,
            potential_pitfalls=[str(x) for x in (raw.get("potential_pitfalls") or []) if x],
            optimization_ideas=[str(x) for x in (raw.get("optimization_ideas") or []) if x],
        )
    except Exception:
        return None


def _split_by_category(issues: List[CodeIssue]) -> Dict[str, List[CodeIssue]]:
    buckets: Dict[str, List[CodeIssue]] = {
        "syntax_errors": [],
        "bugs": [],
        "security_issues": [],
        "performance_issues": [],
        "quality_issues": [],
        "suggestions": [],
    }
    for issue in issues:
        if issue.category == "Syntax Error":
            buckets["syntax_errors"].append(issue)
        elif issue.category == "Bug":
            buckets["bugs"].append(issue)
        elif issue.category == "Security":
            buckets["security_issues"].append(issue)
        elif issue.category == "Performance":
            buckets["performance_issues"].append(issue)
        elif issue.category == "Code Quality":
            buckets["quality_issues"].append(issue)
        else:
            buckets["suggestions"].append(issue)
    return buckets


def _collect_all_issues(result: AnalysisResult) -> List[CodeIssue]:
    return (
        result.syntax_errors
        + result.bugs
        + result.security_issues
        + result.performance_issues
        + result.quality_issues
        + result.suggestions
    )


def execute_code_analysis(
    code: str,
    language: Optional[str] = None,
    mode: AnalysisMode = "complete",
    filename: str = "untitled",
    description: Optional[str] = None,
    question: Optional[str] = None,
    include_static_analysis: bool = True,
    include_ai: bool = True,
    provider: Optional[AIProvider] = None,
    detection_override: Optional[DetectionInfo] = None,
) -> AnalysisResult:
    """Run auto language detection + real static analysis + real AI review (never fabricating AI output)."""
    det = detection_override
    if det is None:
        raw_det = detect_language(code, filename if filename != "untitled" else None)
        det = DetectionInfo(**raw_det.to_dict())

    effective_lang = language or (det.language if det.recognized else "Unknown")
    if effective_lang == "Unknown":
        return AnalysisResult(
            summary=det.reason or "Language Not Recognized. Upload a file with an extension or paste more source code.",
            language="Unknown",
            detection=det,
            quality_score=0,
            risk_level="Unknown",
            total_issues=0,
            static_analyzers=[],
            ai_status="skipped",
        )

    static_issues: List[CodeIssue] = []
    static_statuses = []
    if include_static_analysis:
        static_issues, static_statuses = run_static_analysis(code, effective_lang, filename=filename)

    ai_provider = provider or get_ai_provider()
    ai_status = "skipped"
    ai_error: Optional[str] = None
    ai_issues: List[CodeIssue] = []
    ai_summary: Optional[str] = None
    ai_score: Optional[int] = None
    ai_risk: Optional[str] = None
    corrected_code: Optional[str] = None
    change_summary: List[str] = []
    explanation: Optional[ExplanationResult] = None

    if include_ai:
        if not ai_provider.is_configured():
            ai_status = "not_configured"
            ai_error = (
                "AI Not Configured: Set GEMINI_API_KEY in backend/.env to enable Gemini AI analysis and auto-fixing. "
                "Only local static analysis ran."
            )
        else:
            try:
                raw_ai = ai_provider.analyze_code(
                    code=code,
                    language=effective_lang,
                    mode=mode,
                    filename=filename,
                    description=description,
                    question=question,
                    static_findings=[i.model_dump() for i in static_issues],
                )
                ai_status = "completed"
                ai_summary = str(raw_ai.get("summary") or "").strip() or None

                raw_score = raw_ai.get("quality_score")
                if isinstance(raw_score, (int, float)):
                    ai_score = max(0, min(100, int(round(raw_score))))

                if raw_ai.get("risk_level") in VALID_RISKS:
                    ai_risk = raw_ai["risk_level"]

                for key, default_cat in [
                    ("syntax_errors", "Syntax Error"),
                    ("bugs", "Bug"),
                    ("security_issues", "Security"),
                    ("performance_issues", "Performance"),
                    ("quality_issues", "Code Quality"),
                    ("suggestions", "Suggestion"),
                    ("issues", "Bug"),
                ]:
                    items = raw_ai.get(key) or []
                    if isinstance(items, list):
                        for idx, item in enumerate(items, start=1):
                            coerced = _coerce_issue(item, default_cat, idx)
                            if coerced:
                                ai_issues.append(coerced)

                if isinstance(raw_ai.get("corrected_code"), str) and raw_ai["corrected_code"].strip():
                    corrected_code = raw_ai["corrected_code"]
                if isinstance(raw_ai.get("change_summary"), list):
                    change_summary = [str(x) for x in raw_ai["change_summary"] if x]
                elif isinstance(raw_ai.get("correction_summary"), str) and raw_ai["correction_summary"].strip():
                    change_summary = [raw_ai["correction_summary"].strip()]

                explanation = _coerce_explanation(raw_ai.get("explanation"))
            except AINotConfiguredError as exc:
                ai_status = "not_configured"
                ai_error = str(exc)
            except AIError as exc:
                ai_status = "failed"
                ai_error = str(exc)
            except Exception as exc:
                logger.exception("Unexpected error during AI analysis: %s", type(exc).__name__)
                ai_status = "failed"
                ai_error = "AI analysis failed due to an unexpected upstream error. Please retry."

    merged_issues = deduplicate_issues(static_issues + ai_issues)
    # Attach exact file_path and original problematic source line (never invent line/column numbers)
    src_lines = code.splitlines()
    for iss in merged_issues:
        if not iss.file_path and filename:
            iss.file_path = filename
        if not iss.code_snippet and iss.line_number and 1 <= iss.line_number <= len(src_lines):
            iss.code_snippet = src_lines[iss.line_number - 1].rstrip()[:300]

    buckets = _split_by_category(merged_issues)

    # Auto-validate corrected_code safely (static/syntax checks only — ZERO code execution)
    validation: Optional[VerificationResult] = None
    if corrected_code and corrected_code.strip():
        try:
            scored_before = [i for i in merged_issues if i.category != "Suggestion"]
            validation = verify_fixed_code(
                original_code=code,
                corrected_code=corrected_code,
                filename=filename,
                language=effective_lang,
                original_issues=scored_before,
                use_ai=False,
            )
        except Exception:
            validation = None

    scored_issues = [i for i in merged_issues if i.category != "Suggestion"]
    static_score, static_risk = compute_score_and_risk(scored_issues)

    if ai_status == "completed" and ai_score is not None:
        has_confirmed_static = any(s.executed for s in static_statuses)
        final_score = min(ai_score, static_score) if has_confirmed_static else ai_score
    else:
        final_score = static_score

    risk_order = {"Minimal": 0, "Low": 1, "Medium": 2, "High": 3, "Critical": 4, "Unknown": 0}
    final_risk = static_risk
    if ai_risk and risk_order.get(ai_risk, 0) > risk_order.get(final_risk, 0):
        final_risk = ai_risk

    if ai_summary:
        summary = ai_summary
    elif any(s.executed for s in static_statuses):
        ran = ", ".join(s.name for s in static_statuses if s.executed)
        summary = (
            f"Detected {effective_lang} ({det.confidence}% confidence). "
            f"Static analysis ({ran}) completed with {len(merged_issues)} finding(s)."
            + (f" {ai_error}" if ai_error else "")
        )
    else:
        summary = ai_error or f"No local static analyzer ran for {effective_lang} and AI analysis was unavailable."

    return AnalysisResult(
        summary=summary,
        language=effective_lang,
        detection=det,
        quality_score=final_score,
        risk_level=final_risk,
        total_issues=len(merged_issues),
        syntax_errors=buckets["syntax_errors"],
        bugs=buckets["bugs"],
        security_issues=buckets["security_issues"],
        performance_issues=buckets["performance_issues"],
        quality_issues=buckets["quality_issues"],
        suggestions=buckets["suggestions"],
        corrected_code=corrected_code,
        change_summary=change_summary,
        validation=validation,
        explanation=explanation,
        static_analyzers=static_statuses,
        ai_status=ai_status,
        ai_provider=ai_provider.provider_name if ai_status == "completed" else None,
        ai_model=ai_provider.model_name if ai_status == "completed" else None,
        ai_error=ai_error,
    )


def _issue_sig(issue: CodeIssue) -> str:
    return f"{issue.category}|{(issue.rule_id or '').upper()}|{issue.title.lower()[:60]}"


def verify_fixed_code(
    original_code: str,
    corrected_code: str,
    filename: Optional[str] = None,
    language: Optional[str] = None,
    original_issues: Optional[List[CodeIssue]] = None,
    use_ai: bool = True,
) -> VerificationResult:
    """Re-detect language, re-run static/AI checks on corrected code, and diff issues honestly."""
    orig_det = detect_language(original_code, filename)
    fix_det = detect_language(corrected_code, filename)
    orig_lang = language or orig_det.language
    fix_lang = fix_det.language if fix_det.recognized else orig_lang

    if original_issues is not None and len(original_issues) > 0:
        before_issues = original_issues
    else:
        before_res = execute_code_analysis(
            code=original_code,
            language=orig_lang,
            filename=filename or "original",
            include_ai=False,
        )
        before_issues = [i for i in _collect_all_issues(before_res) if i.category != "Suggestion"]

    after_res = execute_code_analysis(
        code=corrected_code,
        language=fix_lang,
        filename=filename or "corrected",
        include_static_analysis=True,
        include_ai=use_ai,
    )
    after_issues = [i for i in _collect_all_issues(after_res) if i.category != "Suggestion"]

    before_map = {_issue_sig(i): i for i in before_issues}
    after_map = {_issue_sig(i): i for i in after_issues}

    fixed_issues = [iss for sig, iss in before_map.items() if sig not in after_map]
    remaining_issues = [iss for sig, iss in after_map.items() if sig in before_map]
    new_issues = [iss for sig, iss in after_map.items() if sig not in before_map]

    ran_any_static = any(s.executed for s in after_res.static_analyzers)
    if not ran_any_static:
        status = "no_static_issues" if len(after_issues) == 0 else "no_change"
        validation_label = "Fixed but not validated"
        summary = (
            f"No native static validator executed for {fix_lang}. "
            "Review the proposed changes manually before applying."
        )
    elif len(after_issues) == 0 and len(before_issues) == 0:
        status = "no_static_issues"
        validation_label = "Fixed and validated"
        summary = "No issues reported in either original or corrected code by the checks that ran."
    elif len(after_issues) == 0 and len(fixed_issues) > 0:
        status = "improved"
        validation_label = "Fixed and validated"
        summary = f"Resolved all {len(fixed_issues)} detected issue(s) with no new issues found by static validation."
    elif len(after_issues) < len(before_issues) and len(new_issues) == 0:
        status = "improved"
        validation_label = "Still unresolved"
        summary = f"Resolved {len(fixed_issues)} issue(s); {len(remaining_issues)} still unresolved."
    elif len(after_issues) > len(before_issues) or len(new_issues) > len(fixed_issues):
        status = "regressed"
        validation_label = "Needs manual review"
        summary = f"Warning: {len(new_issues)} new issue(s) appeared after the fix ({len(fixed_issues)} resolved)."
    else:
        status = "no_change" if len(fixed_issues) == 0 else "improved"
        validation_label = "Needs manual review" if len(new_issues) > 0 else "Still unresolved"
        summary = f"Resolved {len(fixed_issues)} issue(s), {len(remaining_issues)} remaining, {len(new_issues)} new."

    return VerificationResult(
        original_language=orig_lang,
        fixed_language=fix_lang,
        issues_before=len(before_issues),
        issues_after=len(after_issues),
        fixed_issues=fixed_issues,
        remaining_issues=remaining_issues,
        new_issues=new_issues,
        static_analyzers=after_res.static_analyzers,
        status=status,
        validation_label=validation_label,
        summary=summary,
        ai_status=after_res.ai_status,
    )


def persist_analysis(
    db: Session,
    result: AnalysisResult,
    filename: str,
    mode: AnalysisMode,
    source_code: str,
    source_type: str = "editor",
    repository_url: Optional[str] = None,
    store_source_code: bool = False,
) -> Analysis:
    critical_sec = sum(1 for i in result.security_issues if i.severity == "Critical")
    ai_used = result.ai_model if result.ai_status == "completed" and result.ai_model else "none"

    record = Analysis(
        language=result.language,
        filename=filename[:255] if filename else "untitled",
        analysis_mode=mode,
        summary=result.summary,
        quality_score=result.quality_score,
        risk_level=result.risk_level,
        total_issues=result.total_issues,
        bugs_count=len(result.bugs) + len(result.syntax_errors),
        security_count=len(result.security_issues),
        critical_security_count=critical_sec,
        performance_count=len(result.performance_issues),
        quality_count=len(result.quality_issues),
        source_type=source_type,
        repository_url=repository_url,
        ai_used=ai_used,
        results_json=result.model_dump_json(),
    )
    db.add(record)
    db.flush()

    source_hash = hashlib.sha256(source_code.encode("utf-8", errors="replace")).hexdigest()
    file_rec = AnalysisFile(
        analysis_id=record.id,
        filename=filename[:500] if filename else "untitled",
        language=result.language,
        source_hash=source_hash,
        source_code=source_code if store_source_code else None,
        size_bytes=len(source_code.encode("utf-8", errors="replace")),
    )
    db.add(file_rec)
    db.commit()
    db.refresh(record)
    return record


def analysis_to_summary(record: Analysis) -> Dict[str, Any]:
    has_source = any(bool(f.source_code) for f in (record.files or []))
    return {
        "id": record.id,
        "filename": record.filename,
        "language": record.language,
        "analysis_mode": record.analysis_mode,
        "summary": record.summary,
        "quality_score": record.quality_score,
        "risk_level": record.risk_level,
        "total_issues": record.total_issues,
        "bugs_count": record.bugs_count,
        "security_count": record.security_count,
        "critical_security_count": record.critical_security_count,
        "performance_count": record.performance_count,
        "quality_count": record.quality_count,
        "source_type": record.source_type,
        "repository_url": record.repository_url,
        "ai_used": record.ai_used,
        "source_stored": has_source,
        "created_at": record.created_at.isoformat() if record.created_at else "",
    }
