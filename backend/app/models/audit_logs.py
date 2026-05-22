from sqlalchemy import ForeignKey, DateTime, String, Integer, JSON
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime, timezone
from typing import Optional
from app.models.users import Base  

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    
    action: Mapped[str] = mapped_column(String(100)) # e.g., "UPDATE_STOCK", "DELETE_PRODUCT"
    table_name: Mapped[str] = mapped_column(String(50))
    record_id: Mapped[int] = mapped_column(Integer)
    
    # Store the changes as JSON for easy reporting
    old_values: Mapped[Optional[dict]] = mapped_column(JSON) 
    new_values: Mapped[Optional[dict]] = mapped_column(JSON)
    
    ip_address: Mapped[Optional[str]] = mapped_column(String(45))
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))