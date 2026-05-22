from sqlalchemy.ext.asyncio import AsyncSession
from app.models.audit_logs import AuditLog
from typing import Optional

class AuditService:
    @staticmethod
    async def log_action(
        db: AsyncSession,
        user_id: Optional[int],
        action: str,
        table_name: str,
        record_id: int,
        old_values: Optional[dict] = None,
        new_values: Optional[dict] = None,
        ip_address: Optional[str] = None
    ):
        """Standardized method to record system changes."""
        log_entry = AuditLog(
            user_id=user_id,
            action=action,
            table_name=table_name,
            record_id=record_id,
            old_values=old_values,
            new_values=new_values,
            ip_address=ip_address
        )
        db.add(log_entry)
        await db.flush()