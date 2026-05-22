"""
Signup Schema — Self-service tenant registration

Combines tenant creation + admin user creation in a single request.
"""

from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional
import re


class TenantSignup(BaseModel):
    """
    Public signup form: creates a new tenant and its first admin user.

    Fields:
    - company_name:    org name → becomes the tenant name
    - admin_email:     email for the first admin user
    - admin_password:  strong password (same rules as UserCreate)
    - admin_full_name: optional display name
    """
    company_name: str = Field(
        ..., min_length=2, max_length=100,
        description="Company or organization name"
    )
    admin_email: EmailStr = Field(
        ..., description="Email for the admin account"
    )
    admin_password: str = Field(
        ..., min_length=8, max_length=100,
        description="Admin account password"
    )
    admin_full_name: Optional[str] = Field(
        None, max_length=100,
        description="Admin display name"
    )

    @field_validator("admin_password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        if not re.search(r"[A-Z]", v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not re.search(r"[a-z]", v):
            raise ValueError("Password must contain at least one lowercase letter")
        if not re.search(r"\d", v):
            raise ValueError("Password must contain at least one digit")
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', v):
            raise ValueError("Password must contain at least one special character")
        return v
