"""
Pydantic Schemas for Users and Tenants
"""

from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional

class TenantBase(BaseModel):
    """Base tenant fields"""
    name: str = Field(..., min_length=2, max_length=100, description="Company/Organization name")

class TenantCreate(TenantBase):
    """
    Schema for creating a new tenant
    
    IMPORTANT: schema_name will be auto-generated from name
    Example: "Acme Corp" → "tenant_acme_corp"
    """
    pass

class TenantUpdate(TenantBase):
    name: Optional[str] = None
    schema_name: Optional[str] = None
    plan: Optional[str] = None
    is_active: Optional[bool] = None

class TenantResponse(TenantBase):
    """What gets returned when querying tenants"""
    id: int
    schema_name: str
    plan: str
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True  # Allows SQLAlchemy model → Pydantic