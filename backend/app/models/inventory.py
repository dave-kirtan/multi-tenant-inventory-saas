from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base

class Inventory(Base):
    """
    Inventory Model - Stock levels and locations
    
    Lives in: tenant-specific schema
    Purpose: Track current stock levels for products
    """
    __tablename__ = "inventory"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Product relationship
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    product = relationship("Product", back_populates="inventory_records")
    
    # Stock levels
    quantity = Column(Integer, nullable=False, default=0)
    reserved_quantity = Column(Integer, default=0)  # For pending orders
    
    # Location (simplified - could be FK to Warehouse table)
    warehouse_location = Column(String(100), default="Main Warehouse")
    
    # Reorder thresholds (for alerts/automation)
    min_stock_level = Column(Integer, default=10)
    max_stock_level = Column(Integer, default=1000)
    reorder_point = Column(Integer, default=20)
    
    # Timestamps
    last_restocked_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    def __repr__(self):
        return f"<Inventory(id={self.id}, product_id={self.product_id}, quantity={self.quantity})>"
    
    @property
    def available_quantity(self) -> int:
        """Calculate actually available stock (total - reserved)"""
        return max(0, self.quantity - self.reserved_quantity)
    
    @property
    def needs_reorder(self) -> bool:
        """Check if stock is below reorder point"""
        return self.available_quantity <= self.reorder_point