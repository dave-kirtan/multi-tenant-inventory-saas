"""
User Management Routes

Endpoints for managing users within a tenant.

ACCESS MODEL (read carefully before adding endpoints):
Who can do what                                        
Any user    │  Read own profile, change own password   
ADMIN       │  Read/update/deactivate users in SAME tenant only                             
SUPER_ADMIN │  Read users across all tenants           
  

TENANT ISOLATION:
- Admins query users via get_db() (public schema) but all CRUD
  functions enforce tenant_id matching before making any change.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.security import add_to_blocklist
from app.core.dependencies import get_db, get_current_user, require_role, get_super_admin
from app.core.exceptions import (
    ResourceNotFoundException,
    TenantAccessDeniedException,
    AuthenticationFailedException,
)
from app.services.user_service import (
    update_user,
    change_user_password,
    get_users_by_tenant,
    get_user,
    get_all_users,
    get_user_by_email,
    get_user_count_by_tenant,
    authenticate_user,
    reactivate_user,
    deactivate_user,
    delete_user,
    change_user_role
)
from app.models.users import User, UserRole
from app.schemas.users import (
    UserResponse,
    UserUpdate,
    UserPasswordChange,
    UserListResponse,
)

router = APIRouter(prefix="/users", tags=["Users"])

@router.patch("/me", response_model=UserResponse)
async def update_my_profile(
    update_data: UserUpdate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Update your own profile.

    **Requires:** Any authenticated user

    **Allowed fields:** `full_name` only.
    Attempting to change `role` or `is_active` here is silently
    ignored — those require ADMIN and go through a different endpoint.

    **Returns:** Updated user object
    """
    # Strip fields only admins may change
    safe_update = UserUpdate(full_name=update_data.full_name)

    try:
        user = await update_user(
            session,
            user_id=current_user.id,
            user_data=safe_update,
            current_user=current_user,
        )
        return user
    except ResourceNotFoundException:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")


@router.post("/me/change-password", response_model=UserResponse)
async def change_my_password(
    payload: UserPasswordChange,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Change your own password.

    **Requires:** Any authenticated user

    **Security:** You must provide your current password.
    This prevents a stolen JWT token from being used to permanently lock an account.

    **Returns:** Updated user object
    """
    try:
        user = await change_user_password(
            session,
            user_id=current_user.id,
            current_password=payload.current_password,
            new_password=payload.new_password,
            requesting_user=current_user,
        )
        return user
    except AuthenticationFailedException as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=e.detail)


#  TENANT ADMIN — manage users within own tenant
@router.get("", response_model=UserListResponse)
async def list_tenant_users(
    skip: int = Query(0, ge=0, description="Pagination offset"),
    limit: int = Query(50, ge=1, le=200, description="Max results"),
    active_only: bool = Query(False, description="Only active users"),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
):
    """
    List all users in your tenant.

    **Requires:** ADMIN role

    **Query parameters:**
    - `skip` / `limit` — pagination
    - `active_only` — filter deactivated accounts out

    **Returns:** Paginated user list with metadata

    **Tenant isolation:** You only see users from your own tenant.
    Super admins see all users (use /admin/users for cross-tenant queries).
    """
    tenant_id = current_user.tenant_id

    users = await get_users_by_tenant(
        session,
        tenant_id=tenant_id,
        skip=skip,
        limit=limit,
        active_only=active_only,
    )
    total = await get_user_count_by_tenant(session, tenant_id)

    return UserListResponse(users=users, total=total, skip=skip, limit=limit)


@router.get("/{user_id}", response_model=UserResponse)
async def get_user_by_id(
    user_id: int,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
):
    """
    Get a specific user by ID.

    **Requires:** ADMIN role

    **Tenant isolation:** Returns 403 if user belongs to a different tenant.

    **Returns:** User object

    **Errors:**
    - 404: User not found
    - 403: User is in a different tenant
    """
    user = await get_user(session, user_id)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with ID {user_id} not found",
        )

    # Enforce tenant isolation manually (user lives in public schema)
    if current_user.role != UserRole.SUPER_ADMIN:
        if user.tenant_id != current_user.tenant_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access to this user is not permitted.",
            )

    return user


@router.patch("/{user_id}", response_model=UserResponse)
async def update_user_by_id(
    user_id: int,
    update_data: UserUpdate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
):
    """
    Update a user's profile or role.

    **Requires:** ADMIN role

    **Updatable fields:**
    - `full_name` — anyone with permission
    - `role` — only ADMIN; cannot promote someone above your own role
    - `is_active` — only ADMIN (use deactivate/activate endpoints for clarity)

    **Returns:** Updated user object

    **Errors:**
    - 404: User not found
    - 403: Attempting to change a user in another tenant
    """
    try:
        user = await update_user(
            session,
            user_id=user_id,
            user_data=update_data,
            current_user=current_user,
        )
        return user
    except ResourceNotFoundException:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with ID {user_id} not found",
        )
    except TenantAccessDeniedException as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=e.detail)
    except AuthenticationFailedException as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=e.detail)


@router.post("/{user_id}/change-password", response_model=UserResponse)
async def admin_change_user_password(
    user_id: int,
    payload: UserPasswordChange,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
):
    """
    Admin-initiated password reset for a user.

    **Requires:** ADMIN role

    **Security difference from /me/change-password:**
    An admin does NOT need to know the user's current password — this
    enables forced resets (e.g., compromised account). The admin's own
    `current_password` field in the payload is used to verify the admin's
    identity instead.

    **Returns:** Updated user object
    """
    # Verify the admin's own identity before making changes
    admin_verified = await authenticate_user(
        session,
        credentials=type("_creds", (), {
            "email": current_user.email,
            "password": payload.current_password,
        })(),
    )
    if not admin_verified:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin password verification failed",
        )

    try:
        user = await change_user_password(
            session,
            user_id=user_id,
            current_password=payload.current_password,
            new_password=payload.new_password,
            requesting_user=current_user,  # Admin bypass — skips user's current pwd
        )
        return user
    except ResourceNotFoundException:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User {user_id} not found")
    except TenantAccessDeniedException as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=e.detail)


@router.post("/{user_id}/deactivate", response_model=UserResponse)
async def deactivate_user_by_id(
    user_id: int,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
):
    """
    Deactivate a user (soft delete).

    **Requires:** ADMIN role

    Deactivated users:
    - Cannot log in
    - Existing tokens are effectively invalidated on next validation
    - All their data is preserved
    - Can be reactivated at any time

    **Returns:** Updated user object with `is_active: false`

    **Errors:**
    - 400: Cannot deactivate yourself
    - 404: User not found
    - 403: User is in a different tenant
    """
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account",
        )

    try:
        user = await deactivate_user(session, user_id, current_user)
        return user
    except ResourceNotFoundException:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User {user_id} not found")
    except TenantAccessDeniedException as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=e.detail)
    except AuthenticationFailedException as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=e.detail)


@router.post("/{user_id}/activate", response_model=UserResponse)
async def activate_user(
    user_id: int,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
):
    """
    Reactivate a previously deactivated user.

    **Requires:** ADMIN role

    **Returns:** Updated user object with `is_active: true`
    """
    try:
        user = await reactivate_user(session, user_id, current_user)
        return user
    except ResourceNotFoundException:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User {user_id} not found")
    except TenantAccessDeniedException as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=e.detail)
    except AuthenticationFailedException as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=e.detail)


@router.post("/{user_id}/change-role", response_model=UserResponse)
async def change_user_role_by_id(
    user_id: int,
    new_role: UserRole = Query(..., description="New role to assign"),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
):
    """
    Change a user's role.

    **Requires:** ADMIN role

    **Security rule:** You cannot assign a role higher than your own.
    An ADMIN cannot promote someone to SUPER_ADMIN.

    **Returns:** Updated user object
    """
    # Prevent privilege escalation
    role_hierarchy = {
        UserRole.VIEWER: 1,
        UserRole.MANAGER: 2,
        UserRole.ADMIN: 3,
        UserRole.SUPER_ADMIN: 4,
    }
    if role_hierarchy[new_role] > role_hierarchy[current_user.role]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Cannot assign role '{new_role.value}' — it exceeds your own role",
        )

    try:
        user = await change_user_role(session, user_id, new_role, current_user)
        return user
    except ResourceNotFoundException:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User {user_id} not found")
    except TenantAccessDeniedException as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=e.detail)
    except AuthenticationFailedException as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=e.detail)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user_by_id(
    user_id: int,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
):
    """
    Permanently delete a user.

    **Requires:** ADMIN role

    **Returns:** 204 No Content

    **Errors:**
    - 400: Cannot delete yourself
    - 404: User not found
    - 403: User is in a different tenant
    """
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own account",
        )

    try:
        await delete_user(session, user_id, current_user)
        return None
    except ResourceNotFoundException:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User {user_id} not found")
    except TenantAccessDeniedException as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=e.detail)
    except AuthenticationFailedException as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=e.detail)

#  SUPER ADMIN — cross-tenant visibility

@router.get("/admin/all", response_model=UserListResponse)
async def list_all_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    session: AsyncSession = Depends(get_db),
    _admin: User = Depends(get_super_admin),
):
    """
    List ALL users across ALL tenants.

    **SUPER ADMIN ONLY**

    Used by platform administrators for support, auditing,
    and cross-tenant monitoring.

    **Returns:** Paginated user list across all tenants
    """
    from sqlalchemy import func
    from sqlalchemy.future import select as sa_select
    from app.models.users import User as UserModel

    users = await get_all_users(session, skip=skip, limit=limit)

    total_result = await session.execute(
        sa_select(func.count(UserModel.id))
    )
    total = total_result.scalar() or 0

    return UserListResponse(users=users, total=total, skip=skip, limit=limit)