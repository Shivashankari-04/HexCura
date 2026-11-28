import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.config import get_settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Sliding-window limiter per client IP (in-memory, single instance)."""

    def __init__(self, app):
        super().__init__(app)
        self.hits: dict[str, deque] = defaultdict(deque)

    async def dispatch(self, request, call_next):
        if request.url.path in ("/health", "/events"):
            return await call_next(request)
        limit = 20 if request.url.path == "/auth/login" else get_settings().rate_limit_per_min
        ip = request.client.host if request.client else "?"
        key = f"{ip}:{'login' if limit == 20 else 'api'}"
        now = time.monotonic()
        q = self.hits[key]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= limit:
            return JSONResponse({"detail": "Rate limit exceeded"}, status_code=429)
        q.append(now)
        return await call_next(request)
