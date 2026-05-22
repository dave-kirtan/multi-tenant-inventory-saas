"""
Rate Limiting

RATE LIMIT STRATEGY:
─────────────────────────────────────────────────────────────
Endpoint group          Limit           Reason
─────────────────────────────────────────────────────────────
POST /auth/login        5/minute        Stop brute-force
POST /auth/register     10/minute       Stop mass account creation
POST /*/change-password 5/minute        Stop password hammering
GET  /api/* (general)   200/minute      Normal API usage
POST /api/* (writes)    60/minute       Stop automated write flooding
─────────────────────────────────────────────────────────────
"""

from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from fastapi import Request
from fastapi.responses import JSONResponse


def _get_real_ip(request: Request) -> str:
    """
    Extract the real client IP, respecting proxy headers.

    Order of precedence:
    1. X-Forwarded-For (set by load balancers, take the FIRST IP which is the client)
    2. X-Real-IP (set by Nginx)
    3. request.client.host (direct connection, fallback)
    """
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        # "X-Forwarded-For: client, proxy1, proxy2" — take client (first)
        return forwarded_for.split(",")[0].strip()

    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip.strip()

    return get_remote_address(request)


# Primary limiter instance, It stores counters in memory (per process). 

limiter = Limiter(
    key_func=_get_real_ip,
    default_limits=["200/minute"],   # fallback if no @limiter.limit() decorator
)

# Named limit strings 
LIMIT_AUTH_LOGIN        = "5/minute"    # brute-force protection
LIMIT_AUTH_REGISTER     = "10/minute"   # account creation flood
LIMIT_PASSWORD_CHANGE   = "5/minute"    # password hammering
LIMIT_WRITE_OPERATIONS  = "60/minute"   # POST/PATCH/DELETE endpoints
LIMIT_READ_OPERATIONS   = "200/minute"  # GET endpoints


# Custom 429 response

async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    """
    Return a structured JSON 429 response instead of the plain-text
    default from slowapi.

    The Retry-After header tells well-behaved clients (and API gateways)
    how long to wait before trying again.

    Response shape matches the rest of the API ({"detail": "..."})
    so clients don't need special-case handling for 429s.
    """
    return JSONResponse(
        status_code=429,
        content={
            "detail": f"Too many requests. Limit: {exc.detail}. Please wait and try again.",
            "retry_after": "60",
        },
        headers={"Retry-After": "60"},
    )