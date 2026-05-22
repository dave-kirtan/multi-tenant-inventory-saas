from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base

class Product(Base):
    """
    Product Model - Products/SKUs managed by the tenant
    
    Lives in: tenant-specific schema
    Purpose: Catalog of products that can be tracked in inventory
    """
    __tablename__ = "products"
    
    id = Column(Integer, primary_key=True, index=True)
    sku = Column(String(50), nullable=False, unique=True, index=True)  # Stock Keeping Unit
    name = Column(String(200), nullable=False, index=True)
    description = Column(Text)
    category = Column(String(100), index=True)  # Electronics, Food, etc.
    
    # Pricing
    unit_price = Column(Float, nullable=False)  # Cost per unit
    currency = Column(String(3), default="USD")  # ISO 4217 currency code
    
    # Physical attributes
    weight = Column(Float)  # in kg
    dimensions = Column(String(50))  # "10x5x3 cm"
    
    # Supplier relationship
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False, index=True)
    supplier = relationship("Supplier", back_populates="products")
    
    # Relationships
    inventory_records = relationship("Inventory", back_populates="product", cascade="all, delete-orphan")
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    def __repr__(self):
        return f"<Product(id={self.id}, sku={self.sku}, name={self.name})>"
