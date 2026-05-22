"""
User and Tenant Models for Multi-Tenant SaaS

KEY CONCEPTS:
1. These models live in the PUBLIC schema (not tenant-specific)
2. User belongs to ONE tenant (enforced by foreign key)
3. Passwords are NEVER stored in plaintext (hashed with bcrypt)
4. UserRole enum provides RBAC foundation
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Enum as SQLEnum, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base
import enum

class UserRole(str, enum.Enum):
    """
    Role-Based Access Control (RBAC) roles
    - SUPER_ADMIN: Platform administrator (manages all tenants)
    - ADMIN: Tenant administrator (full access within tenant)
    - MANAGER: Can create/update/delete resources
    - VIEWER: Read-only access
    """
    SUPER_ADMIN = "super_admin"
    ADMIN = "admin"
    MANAGER = "manager"
    VIEWER = "viewer"

class User(Base):
    """
    User Model - Lives in PUBLIC schema, linked to a tenant
    
    tenant_id: Foreign key ensures user belongs to exactly one tenant
    """
    __tablename__ = "users"
    __table_args__ = {"schema": "public"}  # Users table is in public schema
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)  # bcrypt hash
    full_name = Column(String(100))
    role = Column(SQLEnum(UserRole), default=UserRole.VIEWER, nullable=False)
    
    # Tenant relationship - CRITICAL for data isolation
    tenant_id = Column(Integer, ForeignKey("public.tenants.id"), nullable=False, index=True)
    tenant = relationship("Tenant", back_populates="users")
    
    # Account status
    is_active = Column(Boolean, default=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    last_login = Column(DateTime(timezone=True), nullable=True)
    
    def __repr__(self):
        return f"<User(id={self.id}, email={self.email}, tenant_id={self.tenant_id})>"
    
    def has_permission(self, required_role: UserRole) -> bool:
        """
        Check if user has sufficient permissions
        Role hierarchy: SUPER_ADMIN > ADMIN > MANAGER > VIEWER
        """
        role_hierarchy = {
            UserRole.VIEWER: 1,
            UserRole.MANAGER: 2,
            UserRole.ADMIN: 3,
            UserRole.SUPER_ADMIN: 4
        }
        return role_hierarchy.get(self.role, 0) >= role_hierarchy.get(required_role, 0)