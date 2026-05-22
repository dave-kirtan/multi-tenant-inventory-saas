from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class ErrorLogBase(BaseModel):
    tenant_id: Optional[int]
    status_code: int
    endpoint: str
    method: str
    error_message: str
    detailed_traceback: str


class ErrorLogCreate(ErrorLogBase):
    """Schema that matches what we persist when logging an error."""


class ErrorLogRead(ErrorLogBase):
    id: int
    timestamp: datetime

    model_config = ConfigDict(from_attributes=True)

