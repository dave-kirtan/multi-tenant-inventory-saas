import logging
import traceback
from typing import Optional

from fastapi import HTTPException, Request, status
from fastapi.exceptions import ResponseValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import auth
from app.core.database import db
from app.models.error_logs import ErrorLog


logger = logging.getLogger(__name__)


async def _extract_tenant_id_from_request(request: Request) -> Optional[int]:
    """
    Best-effort extraction of tenant_id from the Authorization header.

    This does NOT enforce authentication — it simply decodes the JWT if
    present and valid so we can tag error logs with the originating tenant.
    """
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return None

    token = auth_header.removeprefix("Bearer ").strip()
    token_data = auth.decode_access_token(token)
    if token_data is None:
        return None

    return token_data.tenant_id


async def persist_error_log(
    request: Request,
    exc: Exception,
    status_code: int | None = None,
) -> None:
    """
    Persist a full error record to the database for observability.

    Any failure in logging must never break the main error response path.
    """
    try:
        tenant_id = await _extract_tenant_id_from_request(request)

        # Prepare traceback string with full stack information
        tb_str = "".join(
            traceback.format_exception(type(exc), exc, exc.__traceback__)
        )

        # Determine status code if not explicitly provided
        resolved_status = status_code
        if resolved_status is None:
            if isinstance(exc, HTTPException):
                resolved_status = exc.status_code
            else:
                resolved_status = status.HTTP_500_INTERNAL_SERVER_ERROR

        # Short, human-readable summary (trimmed to column length).
        # IMPORTANT: Avoid calling str() on complex FastAPI / Pydantic
        # exceptions that may try to render ORM objects (and trigger
        # DetachedInstanceError via __repr__).
        if isinstance(exc, HTTPException):
            raw_message = getattr(exc, "detail", "")  # type: ignore[assignment]
            message = str(raw_message)
        elif isinstance(exc, ResponseValidationError):
            # Don't introspect invalid values; just store a stable summary.
            message = "Response validation failed"
        else:
            try:
                message = str(exc)
            except Exception:
                # Absolute fallback — at least persist the exception type.
                message = exc.__class__.__name__

        error_log = ErrorLog(
            tenant_id=tenant_id,
            status_code=resolved_status,
            endpoint=request.url.path,
            method=request.method,
            error_message=message[:255],
            detailed_traceback=tb_str,
        )

        # Use the shared AsyncDatabaseSession to persist the log
        async for session in db.session():
            assert isinstance(session, AsyncSession)
            async with session.begin():
                session.add(error_log)
            break
    except Exception as logging_exc:  # noqa: BLE001
        # Last line of defense — never let logging failures affect clients
        logger.error(
            "Failed to persist error log: %s",
            logging_exc,
            exc_info=True,
        )

