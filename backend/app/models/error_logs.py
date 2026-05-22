from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ErrorLog(Base):
    """
    Centralized error log for observability and debugging.

    Lives in the PUBLIC schema and references tenants by ID so operators
    can filter logs per-tenant while keeping a single log stream.
    """

    __tablename__ = "error_logs"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # Nullable to support unauthenticated or pre-tenant errors
    tenant_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("public.tenants.id"),
        nullable=True,
        index=True,
    )

    status_code: Mapped[int] = mapped_column(Integer)
    endpoint: Mapped[str] = mapped_column(String(255))
    method: Mapped[str] = mapped_column(String(10))

    # Short human-readable summary of the error
    error_message: Mapped[str] = mapped_column(String(255))

    # Full traceback as a long string for precise debugging
    detailed_traceback: Mapped[str] = mapped_column(Text)

    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

