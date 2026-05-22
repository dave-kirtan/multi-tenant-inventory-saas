import logging

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from app.core.exceptions import SaaSException
from app.core.limiter import rate_limit_exceeded_handler
from app.utils.error_logging import persist_error_log


logger = logging.getLogger(__name__)


async def saas_exception_handler(request: Request, exc: SaaSException):
    """
    Handle custom SaaS exceptions.

    Returns proper HTTP status codes and error messages and records the
    incident in the centralized error log.
    """
    await persist_error_log(request, exc, exc.status_code)
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )


async def http_exception_handler(request: Request, exc: HTTPException):
    """
    Handle generic FastAPI/Starlette HTTP exceptions.

    Even though many of these are expected (e.g., 404), we still record
    them for observability and tracing when debugging tenant issues.
    """
    await persist_error_log(request, exc, exc.status_code)
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )


async def _rate_limit_handler(
    request: Request,
    exc: RateLimitExceeded,
) -> JSONResponse:
    """
    Delegate to the shared SlowAPI handler for rate limit responses.

    We do not persist rate limit events to the error log to avoid noise.
    """
    return await rate_limit_exceeded_handler(request, exc)


async def general_exception_handler(request: Request, exc: Exception):
    """
    Catch-all for unexpected errors.

    Logs the error and returns a generic 500 to the client while persisting
    the full traceback to the error log for post-mortem analysis.
    """
    logger.error("Unexpected error: %s", exc, exc_info=True)

    await persist_error_log(
        request,
        exc,
        status.HTTP_500_INTERNAL_SERVER_ERROR,
    )

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "An unexpected error occurred. Please try again later."
        },
    )


def init_exception_handlers(app: FastAPI) -> None:
    """
    Register all global exception handlers on the FastAPI application.
    """
    app.add_exception_handler(SaaSException, saas_exception_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(Exception, general_exception_handler)
    app.add_exception_handler(RateLimitExceeded, _rate_limit_handler)

