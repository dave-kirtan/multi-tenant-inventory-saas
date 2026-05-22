from typing import AsyncGenerator
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from app.core import auth
from app.core.database import db
from app.core.security import is_blocklisted
from app.core.exceptions import (
    AuthenticationFailedException,
    TenantAccessDeniedException
)
from app.models.users import User, UserRole

# Bearer token scheme 
bearer_scheme = HTTPBearer(description="JWT Bearer Token")


# DATABASE SESSION 

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Provides a database session for public schema (users, tenants)
    """
    async for session in db.session():
        yield session

# AUTHENTICATION 
async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_db)
) -> User:
    """
    Extract and validate JWT token, return current user
    
    Raises:
        AuthenticationFailedException: If token invalid or user not found
    """
    token = credentials.credentials
    
    # Decode JWT
    token_data = auth.decode_access_token(token)
    if token_data is None:
        raise AuthenticationFailedException("Invalid or expired token")
    
    # Check blocklist — catches deactivated users and logged-out sessions
    if token_data.jti and await is_blocklisted(token_data.jti):
        raise AuthenticationFailedException("Token has been revoked. Please log in again.")
    
    # Fetch user from database
    result = await session.execute(
        select(User)
            .options(selectinload(User.tenant))   
            .where(User.id == token_data.user_id)
    )
    user = result.scalar_one_or_none()
    
    if user is None:
        raise AuthenticationFailedException("User not found")
    
    if not user.is_active:
        raise AuthenticationFailedException("User account is disabled")
    
    return user

async def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """
    Ensure user is active (alias for backward compatibility)
    """
    return current_user

# ROLE-BASED ACCESS CONTROL
def require_role(required_role: UserRole):
    """Dependency factory for role-based access control"""
    async def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if not current_user.has_permission(required_role):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required role: {required_role.value}"
            )
        return current_user
    return role_checker

#  TENANT CONTEXT 
async def get_tenant_db(
    current_user: User = Depends(get_current_user)
) -> AsyncGenerator[AsyncSession, None]:
    """
    Provides a database session scoped to current user's tenant schema
    
    Example:
        User from "Acme Corp" (tenant_id=1, schema="tenant_acme")
        → All queries run in "tenant_acme" schema
        → Cannot access data from other tenants
    """
    tenant_schema = current_user.tenant.schema_name

    async for session in db.get_tenant_session(tenant_schema):
        yield session


async def verify_tenant_access(
    tenant_id: int,
    current_user: User = Depends(get_current_user)
) -> None:
    """
    Verify user belongs to specified tenant
    
    Raises:
        TenantAccessDeniedException: If user tries to access another tenant
    """
    if current_user.tenant_id != tenant_id:
        raise TenantAccessDeniedException()

# SUPER ADMIN ONLY

async def get_super_admin(
    current_user: User = Depends(require_role(UserRole.SUPER_ADMIN))
) -> User:
    """Dependency for super-admin-only endpoints"""
    return current_user