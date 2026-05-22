from pydantic import BaseModel, Field, field_validator, model_validator
from datetime import datetime
from typing import Optional, Any
from app.schemas.product import ProductResponse

class InventoryBase(BaseModel):
    """Shared inventory fields"""
    product_id: int
    quantity: int = Field(..., ge=0, description="Quantity cannot be negative")
    reserved_quantity: int = Field(default=0, ge=0)
    warehouse_location: str = Field(default="Main Warehouse", max_length=100)
    min_stock_level: int = Field(default=10, ge=0)
    max_stock_level: int = Field(default=1000, ge=0)
    reorder_point: int = Field(default=20, ge=0)


class InventoryCreate(InventoryBase):
    """Schema for creating inventory record"""
    pass


class InventoryUpdate(BaseModel):
    """Schema for updating inventory - all fields optional"""
    quantity: Optional[int] = Field(None, ge=0)
    reserved_quantity: Optional[int] = Field(None, ge=0)
    warehouse_location: Optional[str] = None
    min_stock_level: Optional[int] = Field(None, ge=0)
    max_stock_level: Optional[int] = Field(None, ge=0)
    reorder_point: Optional[int] = Field(None, ge=0)


class InventoryResponse(InventoryBase):
    """What API returns for inventory queries"""
    id: int
    available_quantity: int  # Computed property
    needs_reorder: bool  # Computed property
    last_restocked_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    # Include product info
    product: Optional['ProductResponse'] = None
    
    class Config:
        from_attributes = True
    
    @model_validator(mode="before")
    @classmethod
    def handle_unloaded_relationships(cls, value: Any) -> Any:
        """
        Safely handle the unloaded `product` relationship.
        Same pattern as ProductResponse above.
        """
        if not hasattr(value, "__dict__"):
            return value

        try:
            _ = value.product
        except Exception:
            object.__setattr__(value, "product", None)

        return value

# BATCH OPERATIONS

class InventoryAdjustment(BaseModel):
    """
    Schema for adjusting inventory levels
    
    USE CASE: Stock arrives, items sold, damaged goods, etc.
    """
    product_id: int
    quantity_change: int = Field(..., description="Positive to add, negative to remove")
    reason: str = Field(..., max_length=200, description="Why this adjustment happened")

    class Config:
        from_attributes = True
    
    @field_validator('reason')
    @classmethod
    def validate_reason(cls, v: str) -> str:
        if not v or v.strip() == "":
            raise ValueError('Adjustment reason cannot be empty')
        return v.strip()