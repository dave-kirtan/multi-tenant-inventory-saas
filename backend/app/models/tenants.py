from sqlalchemy import Column, Integer, String, Boolean, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base

class Tenant(Base):
    """
    Tenant Model - Represents a customer organization
    
    Each tenant gets its own PostgreSQL schema
    - schema_name: The actual PostgreSQL schema (e.g., 'tenant_acme')
    - is_active: Allows us to disable tenants without deleting data
    """
    __tablename__ = "tenants"
    __table_args__ = {"schema": "public"}  # Tenants table is in public schema
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, unique=True)  # "Acme Corp"
    schema_name = Column(String(63), nullable=False, unique=True)  # "tenant_acme"
    
    # Subscription/Plan info (for future Stripe integration)
    plan = Column(String(50), default="free")  # free, pro, enterprise
    is_active = Column(Boolean, default=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationship
    users = relationship("User", back_populates="tenant", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Tenant(id={self.id}, name={self.name}, schema={self.schema_name})>"