"""
HTTP Middleware

Two responsibilities:
1. Request/response logging with timing
2. Security headers on every response
"""

import time
import logging
from uuid import uuid4
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger(__name__)


class LoggingMiddleware(BaseHTTPMiddleware):
    """
    Log every request with method, path, status code, and duration.

    Example log output:
        INFO  req_id=a3f2  START  GET /api/products
        INFO  req_id=a3f2  END    GET /api/products  200  45ms
        INFO  req_id=b7c1  START  POST /api/auth/login
        INFO  req_id=b7c1  END    POST /api/auth/login  401  12ms
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = uuid4().hex[:8]
        start = time.perf_counter()

        logger.info(f"req_id={request_id}  START  {request.method} {request.url.path}")

        try:
            response: Response = await call_next(request)
        except Exception as exc:
            elapsed = (time.perf_counter() - start) * 1000
            logger.error(
                f"req_id={request_id}  ERROR  {request.method} {request.url.path}"
                f"  {elapsed:.1f}ms  unhandled={type(exc).__name__}"
            )
            raise

        elapsed = (time.perf_counter() - start) * 1000
        logger.info(
            f"req_id={request_id}  END    {request.method} {request.url.path}"
            f"  {response.status_code}  {elapsed:.1f}ms"
        )

        # Attach request_id to response so clients can reference it in bug reports
        response.headers["X-Request-ID"] = request_id
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Add security headers to every HTTP response.

    These headers are invisible to normal users but stop entire categories
    of browser-based attacks.

    HEADER BREAKDOWN:
    ─────────────────────────────────────────────────────────────
    X-Content-Type-Options: nosniff
        Stops IE/Chrome from "MIME sniffing" — guessing a different
        content type than what the server declared. Prevents JS injection
        via image uploads etc.

    X-Frame-Options: DENY
        Prevents this API from being embedded in an <iframe>.
        Stops clickjacking attacks where an attacker overlays a transparent
        iframe over a legitimate page to steal clicks.

    X-XSS-Protection: 1; mode=block
        Legacy XSS filter for older IE/Chrome. Modern browsers ignore it,
        but older ones still enforce it. Zero cost to add.

    Strict-Transport-Security (HSTS)
        Tells browsers: "only connect to this domain over HTTPS, for the
        next year". After the first visit, browsers refuse to downgrade
        to HTTP even if instructed to. Stops SSL-stripping attacks.
        max-age=31536000 = 1 year.
        NOT set in development — would break http://localhost.

    Referrer-Policy: strict-origin-when-cross-origin
        Controls what URL is sent in the Referer header. "strict-origin"
        means: send the origin (domain) for cross-origin requests, full
        URL for same-origin. Prevents leaking paths like
        /api/users/42/change-password to third-party scripts.

    Permissions-Policy
        Explicitly disables browser features this API doesn't use.
        Stops compromised third-party JS from activating the camera,
        microphone, or geolocation without user consent.

    Cache-Control: no-store
        Prevents API responses (which contain auth tokens, personal data)
        from being cached by browsers or proxy servers. Especially
        important for responses containing JWTs or user info.
    ─────────────────────────────────────────────────────────────
    """

    def __init__(self, app, is_production: bool = False):
        super().__init__(app)
        self.is_production = is_production

    async def dispatch(self, request: Request, call_next) -> Response:
        response: Response = await call_next(request)

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=(), payment=()"
        )
        response.headers["Cache-Control"] = "no-store"

        # HSTS only in production — breaks localhost development over HTTP
        if self.is_production:
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains"
            )

        return response


class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
    """
    Reject requests whose body exceeds a configured size limit.

    WHY THIS MATTERS:
    Without a size limit, an attacker can POST a 1GB payload that:
    - Exhausts server memory
    - Blocks the event loop while reading
    - Causes an OOM crash

    FastAPI/Starlette reads request bodies lazily — by the time your
    route handler sees the data, it's already in memory. This middleware
    checks Content-Length early and rejects oversized requests before
    any body is read.

    Default: 1MB. Adjust per environment in config.
    For file upload endpoints you would need a higher limit — those
    should be handled separately (e.g., presigned S3 URLs).
    """

    def __init__(self, app, max_body_size: int = 1 * 1024 * 1024):
        super().__init__(app)
        self.max_body_size = max_body_size  # bytes

    async def dispatch(self, request: Request, call_next) -> Response:
        content_length = request.headers.get("Content-Length")

        if content_length:
            try:
                size = int(content_length)
                if size > self.max_body_size:
                    logger.warning(
                        f"Request too large: {size} bytes "
                        f"from {request.client.host if request.client else 'unknown'} "
                        f"on {request.method} {request.url.path}"
                    )
                    return Response(
                        content='{"detail": "Request body too large"}',
                        status_code=413,
                        media_type="application/json",
                    )
            except ValueError:
                pass  # Malformed Content-Length header — let it through, body read will fail naturally

        return await call_next(request)