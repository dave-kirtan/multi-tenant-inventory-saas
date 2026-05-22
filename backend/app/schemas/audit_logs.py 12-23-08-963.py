from pydantic import BaseModel, ConfigDict
from typing import Optional
from datetime import datetime

class AuditLogRead(BaseModel):
    id: int
    user_id: Optional[int]
    action: str
    table_name: str
    record_id: int
    old_values: Optional[dict]
    new_values: Optional[dict]
    timestamp: datetime
    
    model_config = ConfigDict(from_attributes=True)