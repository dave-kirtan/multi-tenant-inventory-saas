"""
Pydantic Schemas for Users and Tenants
"""

from pydantic import BaseModel, EmailStr, Field, field_validator
from datetime import datetime
from typing import Optional
from app.models.users import UserRole
import re

class UserBase(BaseModel):
    """Shared user fields"""
    email: EmailStr = Field(..., description="Valid email address")
    full_name: Optional[str] = Field(None, max_length=100)

class UserCreate(UserBase):
    """
    Schema for user registration
    
    PASSWORD REQUIREMENTS:
    - Minimum 8 characters
    - At least one uppercase, lowercase, digit, special char
    """
    password: str = Field(..., min_length=8, max_length=100)
    role: Optional[UserRole] = UserRole.VIEWER  # Default role
    tenant_id: int = Field(..., description="Tenant this user belongs to")
    
    @field_validator('password')
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        """
        Enforce strong password policy
        
        SECURITY: This prevents weak passwords like "password123"
        """
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters')
        
        if not re.search(r'[A-Z]', v):
            raise ValueError('Password must contain at least one uppercase letter')
        
        if not re.search(r'[a-z]', v):
            raise ValueError('Password must contain at least one lowercase letter')
        
        if not re.search(r'\d', v):
            raise ValueError('Password must contain at least one digit')
        
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', v):
            raise ValueError('Password must contain at least one special character')
        
        return v

class UserUpdate(BaseModel):
    """
    Schema for updating a user's own profile or admin updating another user.

    All fields optional — partial update (PATCH) pattern.

    RULES:
    - Any user can update their own full_name
    - Only ADMIN+ can change role or is_active
    - Password change is handled by a dedicated endpoint
    """
    full_name: Optional[str] = Field(None, max_length=100)
    role: Optional[UserRole] = None        # ADMIN+ only
    is_active: Optional[bool] = None       # ADMIN+ only

class UserPasswordChange(BaseModel):
    """
    Dedicated schema for password changes.

    Keeps password logic separate from general profile updates.
    Requires the current password so a stolen token alone isn't enough.
    """
    current_password: str = Field(..., description="Current password for verification")
    new_password: str = Field(..., min_length=8, max_length=100)

    @field_validator('new_password')
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if not re.search(r'[A-Z]', v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not re.search(r'[a-z]', v):
            raise ValueError('Password must contain at least one lowercase letter')
        if not re.search(r'\d', v):
            raise ValueError('Password must contain at least one digit')
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', v):
            raise ValueError('Password must contain at least one special character')
        return v

class UserLogin(BaseModel):
    """Login credentials - simple email + password"""
    email: EmailStr
    password: str

class UserResponse(UserBase):
    """What gets returned from API"""
    id: int
    role: UserRole
    tenant_id: int
    is_active: bool
    created_at: datetime
    last_login: Optional[datetime] = None
    
    class Config:
        from_attributes = True

class UserListResponse(BaseModel):
    """
    Paginated list of users — includes metadata for the UI.

    Separating this from a plain List[UserResponse] lets us add
    total_count, page, etc. without changing the endpoint signature.
    """
    users: list[UserResponse]
    total: int
    skip: int
    limit: int

class TokenResponse(BaseModel):
    """JWT token response after successful login"""
    access_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds
    user: UserResponse

class TokenData(BaseModel):
    """Data embedded in JWT token payload"""
    user_id: int
    email: str
    tenant_id: int
    role: UserRole
    jti: Optional[str] = None
    exp: Optional[datetime] = None  # Expiration timestamp