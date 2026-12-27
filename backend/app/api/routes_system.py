from app.analyzers.runner import get_available_analyzers
from app.core.config import get_settings
from app.core.constants import SUPPORTED_LANGUAGES
from app.schemas.analysis import AIStatusResponse
from app.services.ai_base import AIError, AINotConfiguredError, AIRateLimitError
from app.services.gemini_provider import get_ai_provider
from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api", tags=["System"])


@router.get("/health")
def health_check():
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "database_type": "sqlite" if settings.is_sqlite else "postgresql",
        "ai_configured": settings.is_gemini_configured,
        "supported_languages": SUPPORTED_LANGUAGES,
    }


@router.get("/ai/models")
def list_ai_models():
    """List generateContent-capable Gemini models available to the configured backend API key (never exposes keys)."""
    provider = get_ai_provider()
    if not provider.is_configured():
        raise HTTPException(
            status_code=503,
            detail="AI Not Configured: Set GEMINI_API_KEY on the backend to list available models.",
        )
    try:
        models = provider.list_available_models()
        active_model, auto_selected = provider.resolve_model()
        return {
            "provider": provider.provider_name,
            "configured_model": get_settings().gemini_model.strip() or None,
            "active_model": active_model,
            "auto_selected": auto_selected,
            "count": len(models),
            "models": models,
        }
    except AINotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except AIRateLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc))
    except AIError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@router.post("/ai/test")
def test_ai_connection():
    """Verify live Gemini API communication strictly from the backend."""
    provider = get_ai_provider()
    if not provider.is_configured():
        raise HTTPException(
            status_code=503,
            detail="AI Not Configured: Set GEMINI_API_KEY on the backend before testing connectivity.",
        )
    try:
        return provider.test_connection()
    except AINotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except AIRateLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc))
    except AIError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@router.get("/ai/status", response_model=AIStatusResponse)
def ai_status():
    provider = get_ai_provider()
    configured = provider.is_configured()
    analyzers = get_available_analyzers()
    if configured:
        message = f"Connected configuration detected for {provider.provider_name} ({provider.model_name})."
        status = "configured"
        model = provider.model_name
    else:
        message = (
            "AI Not Configured. Set GEMINI_API_KEY in backend/.env and restart the server. "
            "Local static analysis remains available."
        )
        status = "not_configured"
        model = None

    return AIStatusResponse(
        provider=provider.provider_name,
        configured=configured,
        model=model,
        status=status,
        message=message,
        static_analyzers_available=analyzers,
    )


@router.get("/settings/limits")
def get_public_limits():
    settings = get_settings()
    return {
        "max_code_size": settings.max_code_size,
        "max_upload_size_mb": settings.max_upload_size_mb,
        "max_zip_files": settings.max_zip_files,
        "max_zip_extracted_mb": settings.max_zip_extracted_mb,
        "max_repo_files": settings.max_repo_files,
        "store_source_code_default": settings.store_source_code_default,
        "rate_limit_per_minute": settings.rate_limit_per_minute,
        "supported_languages": SUPPORTED_LANGUAGES,
    }
