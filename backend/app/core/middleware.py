import time
from collections import defaultdict, deque
from typing import Deque, Dict

from app.core.config import get_settings
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Lightweight sliding-window IP rate limiter for API protection."""

    def __init__(self, app, requests_per_minute: int | None = None):
        super().__init__(app)
        self._override_limit = requests_per_minute
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)

    def _get_limit(self) -> int:
        if self._override_limit is not None:
            return self._override_limit
        return get_settings().rate_limit_per_minute

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path in {"/api/health", "/api/ai/status", "/docs", "/openapi.json", "/redoc"}:
            return await call_next(request)

        # Only strictly rate-limit mutating / compute-heavy endpoints
        if request.method in {"POST", "PUT", "DELETE"} and path.startswith("/api/"):
            client_ip = request.client.host if request.client else "unknown"
            now = time.monotonic()
            window_start = now - 60.0
            bucket = self._buckets[client_ip]
            while bucket and bucket[0] < window_start:
                bucket.popleft()
            limit = self._get_limit()
            if len(bucket) >= limit:
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": "Rate limit exceeded. Please wait before submitting another request.",
                        "error_code": "RATE_LIMIT_EXCEEDED",
                    },
                    headers={"Retry-After": "60"},
                )
            bucket.append(now)

        return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Adds defensive HTTP security headers to all responses."""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        return response
