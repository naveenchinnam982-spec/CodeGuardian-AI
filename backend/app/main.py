import logging
from contextlib import asynccontextmanager

from app.api.routes_analyze import router as analyze_router
from app.api.routes_history import router as history_router
from app.api.routes_reports import router as reports_router
from app.api.routes_repository import router as repository_router
from app.api.routes_system import router as system_router
from app.api.routes_upload import router as upload_router
from app.api.routes_website import router as website_router
from app.core.config import get_settings
from app.core.constants import configure_logging
from app.core.database import Base, engine
from app.core.middleware import RateLimitMiddleware, SecurityHeadersMiddleware
from app.security.zip_handler import cleanup_all_zip_sessions
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

configure_logging()
logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure schema exists for local development (Alembic is provided for migrations)
    Base.metadata.create_all(bind=engine)
    logger.info("CodeGuardian AI backend started (version=%s, ai_configured=%s)", settings.app_version, settings.is_gemini_configured)
    yield
    cleanup_all_zip_sessions()
    logger.info("CodeGuardian AI backend shutdown complete.")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AI-powered code review, bug detection, and security analysis platform.",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins_list,
    allow_origin_regex=settings.allowed_origin_regex.strip() or None,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    clean_errors = []
    for err in exc.errors():
        loc = ".".join(str(x) for x in err.get("loc", []) if x != "body")
        clean_errors.append(f"{loc}: {err.get('msg')}" if loc else err.get("msg", "Invalid input"))
    return JSONResponse(
        status_code=422,
        content={"detail": "; ".join(clean_errors), "error_code": "VALIDATION_ERROR"},
    )


@app.exception_handler(Exception)
async def safe_global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled server error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "An internal server error occurred. Please retry your request.",
            "error_code": "INTERNAL_ERROR",
        },
    )


app.include_router(system_router)
app.include_router(analyze_router)
app.include_router(upload_router)
app.include_router(repository_router)
app.include_router(website_router)
app.include_router(history_router)
app.include_router(reports_router)


@app.get("/")
def root():
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/api/health",
    }
