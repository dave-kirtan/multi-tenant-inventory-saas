"""
Pydantic Schemas for Business Models
"""

from pydantic import BaseModel, Field, field_validator, model_validator
from datetime import datetime
from typing import Optional, Any
from app.schemas.supplier import SupplierResponse

class ProductBase(BaseModel):
    """Shared product fields"""
    sku: str = Field(..., min_length=1, max_length=50, description="Stock Keeping Unit")
    name: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = None
    category: Optional[str] = Field(None, max_length=100)
    unit_price: float = Field(..., gt=0, description="Price must be greater than 0")
    currency: str = Field(default="USD", min_length=3, max_length=3)
    weight: Optional[float] = Field(None, gt=0)
    dimensions: Optional[str] = Field(None, max_length=50)
    supplier_id: int = Field(..., description="ID of the supplier")


class ProductCreate(ProductBase):
    """Schema for creating a product"""
    pass


class ProductUpdate(BaseModel):
    """Schema for updating a product - all fields optional"""
    sku: Optional[str] = Field(None, min_length=1, max_length=50)
    name: Optional[str] = Field(None, min_length=2, max_length=200)
    description: Optional[str] = None
    category: Optional[str] = None
    unit_price: Optional[float] = Field(None, gt=0)
    currency: Optional[str] = Field(None, min_length=3, max_length=3)
    weight: Optional[float] = Field(None, gt=0)
    dimensions: Optional[str] = None
    supplier_id: Optional[int] = None


class ProductResponse(ProductBase):
    """What API returns for product queries"""
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    # Include supplier info (nested response)
    supplier: Optional['SupplierResponse'] = None
    
    class Config:
        from_attributes = True

    @model_validator(mode="before")
    @classmethod
    def handle_unloaded_relationships(cls, value: Any) -> Any:
        """
        Safely read relationship attributes from a SQLAlchemy ORM object.

        WHY THIS EXISTS:
        When `include_supplier=False`, the CRUD query does not call
        selectinload(Product.supplier). The supplier attribute on the
        ORM object is a lazy-load proxy. Pydantic would normally try
        to read it → triggers a DB call outside async context → crash.

        This validator catches that before Pydantic touches the field
        and replaces the proxy with None.
        """
        if not hasattr(value, "__dict__"):
            # Plain dict input (e.g. from tests) 
            return value

        try:
            # Access the attribute to see if it raises
            _ = value.supplier
        except Exception:
            # Relationship not loaded — set a safe sentinel so Pydantic reads None instead of the broken proxy
            object.__setattr__(value, "supplier", None)

        return value