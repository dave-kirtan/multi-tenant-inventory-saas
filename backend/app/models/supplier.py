"""
Tenant-Specific Models: Supplier, Product, Inventory

CRITICAL DESIGN DECISION:
These models DON'T specify a schema at class level because they will be
dynamically created in EACH tenant's schema.

For example:
- Tenant "Acme" → schema "tenant_acme" → tables: suppliers, products, inventory
- Tenant "Globex" → schema "tenant_globex" → tables: suppliers, products, inventory

This is the MAGIC of multi-schema tenancy - same table structure, different schemas.
"""

from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class Supplier(Base):
    """
    Supplier Model - Vendor/Supplier information
    
    Lives in: tenant-specific schema (e.g., tenant_acme.suppliers)
    Purpose: Track who supplies products to this tenant
    """
    __tablename__ = "suppliers"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False, index=True)
    contact_person = Column(String(100))
    email = Column(String(255))
    phone = Column(String(20))
    address = Column(Text)
    
    # Business details
    tax_id = Column(String(50))  # VAT/GST number
    payment_terms = Column(String(100))  # "Net 30", "Net 60", etc.
    
    # Status
    is_active = Column(Boolean, default=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    products = relationship("Product", back_populates="supplier", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Supplier(id={self.id}, name={self.name})>"