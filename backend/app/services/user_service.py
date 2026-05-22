"""
CRUD Operations for User Management

KEY OPERATIONS:
1. Register user (hash password!)
2. Authenticate user (verify password, issue JWT)
3. Get user(s) - for admin dashboards
4. Update user - change role, deactivate
5. Delete user - remove access
"""

from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import and_, update as sql_update
from datetime import datetime, timezone

from app.models.users import User, UserRole
from app.schemas.users import UserCreate, UserUpdate, UserLogin
from app.core import auth
from app.core.exceptions import (
    ResourceNotFoundException,
    AuthenticationFailedException,
    TenantAccessDeniedException, 
    AlreadyExistingResource
)


async def create_user(session: AsyncSession, user_data: UserCreate) -> User:
    """
    Register a new user
    
    Args:
        session: Database session (public schema)
        user_data: UserCreate schema with email, password, etc.
    
    Returns:
        Created User object (without password_hash exposed)
    
    Raises:
        Exception: If email already exists (unique constraint)
    """
    # Hash the password
    hashed_password = auth.hash_password(user_data.password)
    
    # Create user instance
    user = User(
        email=user_data.email,
        password_hash=hashed_password,
        full_name=user_data.full_name,
        role=user_data.role,
        tenant_id=user_data.tenant_id
    )
    
    session.add(user)
    
    try:
        await session.commit()
        await session.refresh(user)
        return user
    except Exception as e:
        await session.rollback()
        # Check if it's a unique constraint violation
        if "unique" in str(e).lower() or "duplicate" in str(e).lower():
            raise AlreadyExistingResource(f"Email with {user_data.email}")

async def authenticate_user(
    session: AsyncSession,
    credentials: UserLogin
) -> Optional[User]:
    """
    Authenticate user with email and password
    
    Args:
        session: Database session
        credentials: UserLogin schema with email and password
    
    Returns:
        User object if authentication successful, None otherwise
    """
    # Get user by email
    result = await session.execute(
        select(User).where(User.email == credentials.email)
    )
    user = result.scalar_one_or_none()
    
    if not user:
        return None
    
    # Verify password
    if not auth.verify_password(credentials.password, user.password_hash):
        return None
    
    # Check if user is active
    if not user.is_active:
        return None
    
    # Update last login timestamp
    user.last_login = datetime.now(timezone.utc)
    await session.commit()
    
    return user


async def get_user(session: AsyncSession, user_id: int) -> Optional[User]:
    """
    Get a user by ID
    
    Args:
        session: Database session
        user_id: User's ID
    
    Returns:
        User object or None
    """
    result = await session.execute(
        select(User).where(User.id == user_id)
    )
    return result.scalar_one_or_none()


async def get_user_by_email(session: AsyncSession, email: str) -> Optional[User]:
    """
    Get a user by email address
    
    Args:
        session: Database session
        email: User's email
    
    Returns:
        User object or None
    """
    result = await session.execute(
        select(User).where(User.email == email)
    )
    return result.scalar_one_or_none()


async def get_users_by_tenant(
    session: AsyncSession,
    tenant_id: int,
    skip: int = 0,
    limit: int = 100,
    active_only: bool = False
) -> List[User]:
    """
    Get all users belonging to a specific tenant
    Use case: Tenant admin viewing their team
    
    Args:
        session: Database session
        tenant_id: Tenant ID
        skip: Pagination offset
        limit: Maximum results
        active_only: If True, only return active users
    
    Returns:
        List of User objects
    """
    query = select(User).where(User.tenant_id == tenant_id)
    
    if active_only:
        query = query.where(User.is_active == True)
    
    query = query.offset(skip).limit(limit)
    
    result = await session.execute(query)
    return result.scalars().all()


async def get_all_users(
    session: AsyncSession,
    skip: int = 0,
    limit: int = 100
) -> List[User]:
    """
    Get all users across all tenants
    Only for SUPER_ADMIN use
    
    Args:
        session: Database session
        skip: Pagination offset
        limit: Maximum results
    
    Returns:
        List of User objects
    """
    result = await session.execute(
        select(User).offset(skip).limit(limit)
    )
    return result.scalars().all()


async def update_user(
    session: AsyncSession,
    user_id: int,
    user_data: UserUpdate,
    current_user: User
) -> User:
    """
    Update user details
    
    Allowed updates:
    - full_name
    - role (if current_user is admin)
    - is_active (if current_user is admin)
    - password (will be hashed)
    
    Args:
        session: Database session
        user_id: User ID to update
        user_data: UserUpdate schema with fields to update
        current_user: User making the update (for authorization)
    
    Returns:
        Updated User object
    
    Raises:
        ResourceNotFoundException: If user doesn't exist
        TenantAccessDeniedException: If trying to update user from different tenant
    """
    user = await get_user(session, user_id)
    
    if not user:
        raise ResourceNotFoundException("User", user_id)
    
    # Check tenant access (unless super admin)
    if current_user.role != UserRole.SUPER_ADMIN:
        if user.tenant_id != current_user.tenant_id:
            raise TenantAccessDeniedException()
    
    # Get update data
    update_data = user_data.model_dump(exclude_unset=True)
    
    # Handle password update (needs hashing)
    if "password" in update_data:
        update_data["password_hash"] = auth.hash_password(update_data.pop("password"))
    
    # Role and is_active can only be changed by admins
    if "role" in update_data or "is_active" in update_data:
        if not current_user.has_permission(UserRole.ADMIN):
            raise AuthenticationFailedException(
                "Only admins can change user roles or active status"
            )
    
    # Apply updates
    for field, value in update_data.items():
        setattr(user, field, value)
    
    await session.commit()
    await session.refresh(user)
    
    return user


async def delete_user(
    session: AsyncSession,
    user_id: int,
    current_user: User
) -> bool:
    """
    Delete a user
    
    SECURITY:
    - Only admins can delete users
    - Can't delete yourself
    - Can only delete users in your tenant (unless super admin)
    
    Args:
        session: Database session
        user_id: User ID to delete
        current_user: User making the deletion
    
    Returns:
        True if deleted successfully
    
    Raises:
        ResourceNotFoundException: If user doesn't exist
        AuthenticationFailedException: If insufficient permissions
        TenantAccessDeniedException: If trying to delete user from different tenant
    """
    # Check permission
    if not current_user.has_permission(UserRole.ADMIN):
        raise AuthenticationFailedException("Only admins can delete users")
    
    user = await get_user(session, user_id)
    
    if not user:
        raise ResourceNotFoundException("User", user_id)
    
    # Can't delete yourself
    if user.id == current_user.id:
        raise AuthenticationFailedException("Cannot delete your own account")
    
    # Check tenant access (unless super admin)
    if current_user.role != UserRole.SUPER_ADMIN:
        if user.tenant_id != current_user.tenant_id:
            raise TenantAccessDeniedException()
    
    await session.delete(user)
    await session.commit()
    
    return True


async def change_user_role(
    session: AsyncSession,
    user_id: int,
    new_role: UserRole,
    current_user: User
) -> User:
    """
    Change a user's role
    
    Convenience function for role updates
    
    Args:
        session: Database session
        user_id: User to update
        new_role: New role to assign
        current_user: Admin making the change
    
    Returns:
        Updated User object
    
    SECURITY: Only admins can change roles
    """
    if not current_user.has_permission(UserRole.ADMIN):
        raise AuthenticationFailedException("Only admins can change user roles")
    
    user = await get_user(session, user_id)
    
    if not user:
        raise ResourceNotFoundException("User", user_id)
    
    # Check tenant access
    if current_user.role != UserRole.SUPER_ADMIN:
        if user.tenant_id != current_user.tenant_id:
            raise TenantAccessDeniedException()
    
    user.role = new_role
    
    await session.commit()
    await session.refresh(user)
    
    return user


async def deactivate_user(
    session: AsyncSession,
    user_id: int,
    current_user: User
) -> User:
    """
    Deactivate a user (soft delete)
    
    Preferred over hard delete - preserves audit trail
    
    Args:
        session: Database session
        user_id: User to deactivate
        current_user: Admin making the change
    
    Returns:
        Updated User object with is_active=False
    """
    if not current_user.has_permission(UserRole.ADMIN):
        raise AuthenticationFailedException("Only admins can deactivate users")
    
    user = await get_user(session, user_id)
    
    if not user:
        raise ResourceNotFoundException("User", user_id)
    
    # Check tenant access
    if current_user.role != UserRole.SUPER_ADMIN:
        if user.tenant_id != current_user.tenant_id:
            raise TenantAccessDeniedException()
    
    user.is_active = False
    
    await session.commit()
    await session.refresh(user)
    
    return user

async def reactivate_user(
    session: AsyncSession,
    user_id: int,
    current_user: User
) -> User:
    """
    Reactivate a previously deactivated user.

    Args:
        session: Database session
        user_id: User to reactivate
        current_user: Admin making the change

    Returns:
        Updated User object with is_active=True
    """
    if not current_user.has_permission(UserRole.ADMIN):
        raise AuthenticationFailedException("Only admins can reactivate users")

    user = await get_user(session, user_id)

    if not user:
        raise ResourceNotFoundException("User", user_id)

    if current_user.role != UserRole.SUPER_ADMIN:
        if user.tenant_id != current_user.tenant_id:
            raise TenantAccessDeniedException()

    user.is_active = True

    await session.commit()
    await session.refresh(user)

    return user


async def change_user_password(
    session: AsyncSession,
    user_id: int,
    current_password: str,
    new_password: str,
    requesting_user: User
) -> User:
    """
    Change a user's password securely.

    Security rules:
    - A user changing their OWN password must provide current_password.
    - An ADMIN changing ANOTHER user's password skips current_password
      verification (useful for forced resets).
    - Tenant isolation is still enforced for admins.

    Args:
        session: Database session
        user_id: User whose password is being changed
        current_password: Existing password (required for self-change)
        new_password: New password (already validated by Pydantic schema)
        requesting_user: The user making the request

    Returns:
        Updated User object

    Raises:
        AuthenticationFailedException: Wrong current password
        TenantAccessDeniedException: Trying to change another tenant's user
        ResourceNotFoundException: User not found
    """
    user = await get_user(session, user_id)

    if not user:
        raise ResourceNotFoundException("User", user_id)

    is_self = requesting_user.id == user_id
    is_admin = requesting_user.has_permission(UserRole.ADMIN)

    # Tenant isolation check
    if requesting_user.role!= UserRole.SUPER_ADMIN:
        if user.tenant_id != requesting_user.tenant_id:
            raise TenantAccessDeniedException()

    # Must be self OR an admin
    if not is_self and not is_admin:
        raise AuthenticationFailedException(
            "You can only change your own password"
        )

    # Self-change always requires current password verification
    if is_self:
        if not auth.verify_password(current_password, user.password_hash):
            raise AuthenticationFailedException("Current password is incorrect")

    user.password_hash = auth.hash_password(new_password)

    await session.commit()
    await session.refresh(user)

    return user


async def get_user_count_by_tenant(
    session: AsyncSession,
    tenant_id: int
) -> int:
    """
    Count users in a tenant — used for pagination metadata.
    """
    from sqlalchemy import func
    result = await session.execute(
        select(func.count(User.id)).where(User.tenant_id == tenant_id)
    )
    return result.scalar() or 0