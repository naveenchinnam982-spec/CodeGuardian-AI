from app.analyzers.runner import compute_score_and_risk
from app.core.constants import normalize_language
from app.core.database import get_db
from app.schemas.analysis import (
    FileAnalysisOutcome,
    RepoAnalyzeRequest,
    RepoAnalyzeResponse,
    RepoInspectRequest,
    RepoInspectResponse,
)
from app.security.github_validator import InvalidGitHubURLError, parse_github_repo_url
from app.services.analysis_service import execute_code_analysis, persist_analysis
from app.services.github_service import GitHubAPIError, fetch_repository_file, inspect_repository
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/repository", tags=["Repository Scanner"])


@router.post("/inspect", response_model=RepoInspectResponse)
async def inspect_github_repo(payload: RepoInspectRequest):
    try:
        meta = await inspect_repository(payload.url)
        return RepoInspectResponse(**meta)
    except InvalidGitHubURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except GitHubAPIError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))


@router.post("/analyze", response_model=RepoAnalyzeResponse)
async def analyze_github_repo(payload: RepoAnalyzeRequest, db: Session = Depends(get_db)):
    try:
        owner, repo = parse_github_repo_url(payload.url)
        meta = await inspect_repository(payload.url)
    except InvalidGitHubURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except GitHubAPIError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))

    default_branch = meta["default_branch"]
    html_url = meta["html_url"]
    outcomes: list[FileAnalysisOutcome] = []
    combined_issues = []
    scores = []

    for file_path in payload.files:
        lang = normalize_language(None, file_path)
        if not lang:
            outcomes.append(
                FileAnalysisOutcome(
                    file_path=file_path,
                    language="Unknown",
                    error="Unsupported file type.",
                )
            )
            continue

        try:
            code = await fetch_repository_file(owner, repo, file_path, default_branch)
        except GitHubAPIError as exc:
            outcomes.append(
                FileAnalysisOutcome(file_path=file_path, language=lang, error=str(exc))
            )
            continue

        result = execute_code_analysis(
            code=code,
            language=lang,
            mode=payload.mode,
            filename=f"{meta['full_name']}/{file_path}",
        )
        record = persist_analysis(
            db=db,
            result=result,
            filename=f"{meta['full_name']}/{file_path}",
            mode=payload.mode,
            source_code=code,
            source_type="github",
            repository_url=html_url,
            store_source_code=payload.store_source_code,
        )
        outcomes.append(
            FileAnalysisOutcome(
                file_path=file_path,
                language=lang,
                analysis_id=record.id,
                result=result,
            )
        )
        scores.append(result.quality_score)
        combined_issues.extend(
            result.syntax_errors + result.bugs + result.security_issues + result.performance_issues + result.quality_issues
        )

    analyzed_count = sum(1 for o in outcomes if o.result is not None)
    _, overall_risk = compute_score_and_risk(combined_issues)
    avg_score = round(sum(scores) / len(scores), 1) if scores else None
    primary_id = next((o.analysis_id for o in outcomes if o.analysis_id), "")

    return RepoAnalyzeResponse(
        repository_url=html_url,
        full_name=meta["full_name"],
        default_branch=default_branch,
        files_analyzed=analyzed_count,
        total_issues=len(combined_issues),
        average_quality_score=avg_score,
        risk_level=overall_risk,
        summary=(
            f"Scanned {analyzed_count} of {len(payload.files)} selected file(s) from {meta['full_name']}. "
            f"Total issues reported: {len(combined_issues)}."
        ),
        file_results=outcomes,
        analysis_id=primary_id,
    )
