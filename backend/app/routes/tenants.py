"""
Tenant Management Routes

Endpoints for managing tenants (organizations)

SECURITY: All endpoints require SUPER_ADMIN role
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional

from app.core.dependencies import get_db, get_super_admin
from app.core.exceptions import AlreadyExistingResource, ResourceNotFoundException
from app.services.tenant_service import (
    create_tenant,
    get_all_tenants,
    get_tenant,
    update_tenant,
    activate_tenant,
    deactivate_tenant,
    delete_tenant,
)
from app.models.users import User
from app.schemas.tenants import TenantCreate, TenantUpdate, TenantResponse

router = APIRouter(prefix="/tenants", tags=["Tenants"])


@router.post("", response_model=TenantResponse, status_code=status.HTTP_201_CREATED)
async def create_tenants(
    tenant_data: TenantCreate,
    session: AsyncSession = Depends(get_db),
    admin: User = Depends(get_super_admin)
):
    """
    Create a new tenant (organization)
    SUPER ADMIN ONLY
    
    Creates:
    1. Tenant record in public.tenants
    2. PostgreSQL schema (e.g., tenant_acme)
    3. Tables in the schema (suppliers, products, inventory)
    
    Requirements:
    - Unique tenant name
    - Valid plan (free, pro, enterprise)
    
    Returns:
    - Created tenant object with generated schema_name
    """
    try:
        tenant = await create_tenant(session, tenant_data)
        return tenant
    except AlreadyExistingResource as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e.detail)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to create tenant: {str(e)}"
        )


@router.get("", response_model=List[TenantResponse])
async def list_tenants(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum records to return"),
    search: Optional[str] = Query(None, description="Search by tenant name"),
    active_only: bool = Query(False, description="Only return active tenants"),
    session: AsyncSession = Depends(get_db),
    admin: User = Depends(get_super_admin)
):
    """
    List all tenants with pagination and filtering
    SUPER ADMIN ONLY
    
    Query Parameters:
    - skip: Pagination offset (default: 0)
    - limit: Max results (default: 100, max: 1000)
    - search: Filter by tenant name (case-insensitive)
    - active_only: Only show active tenants
    
    Returns:
    - List of tenant objects
    """
    tenants = await get_all_tenants(
        session,
        skip=skip,
        limit=limit,
        search=search,
        active_only=active_only
    )
    return tenants


@router.get("/{tenant_id}", response_model=TenantResponse)
async def get_tenants(
    tenant_id: int,
    session: AsyncSession = Depends(get_db),
    admin: User = Depends(get_super_admin)
):
    """
    Get a specific tenant by ID
    SUPER ADMIN ONLY
    
    Returns:
    - Tenant object
    """
    tenant = await get_tenant(session, tenant_id)
    
    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tenant with ID {tenant_id} not found"
        )
    
    return tenant


@router.patch("/{tenant_id}", response_model=TenantResponse)
async def update_tenants(
    tenant_id: int,
    tenant_data: TenantUpdate,
    session: AsyncSession = Depends(get_db),
    admin: User = Depends(get_super_admin)
):
    """
    Update tenant details
    SUPER ADMIN ONLY
    
    Allowed updates:
    - name (display name only - schema name stays the same)
    - plan (free, pro, enterprise)
    - is_active (enable/disable)
    
    Supports partial updates (PATCH)
    
    Returns:
    - Updated tenant object
    """
    try:
        tenant = await update_tenant(session, tenant_id, tenant_data)
        return tenant
    except ResourceNotFoundException:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tenant with ID {tenant_id} not found"
        )


@router.delete("/{tenant_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tenants(
    tenant_id: int,
    session: AsyncSession = Depends(get_db),
    admin: User = Depends(get_super_admin)
):
    """
    Delete a tenant and all its data
    SUPER ADMIN ONLY
    
    Production: Consider soft delete (deactivate) instead
    
    Returns:
    - 204 No Content on success
    """
    try:
        await delete_tenant(session, tenant_id)
        return None  # 204 returns no content
    except ResourceNotFoundException:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tenant with ID {tenant_id} not found"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to delete tenant: {str(e)}"
        )


@router.post("/{tenant_id}/activate", response_model=TenantResponse)
async def activate_tenants(
    tenant_id: int,
    session: AsyncSession = Depends(get_db),
    admin: User = Depends(get_super_admin)
):
    """
    Activate a tenant (set is_active=True)
    
    SUPER ADMIN ONLY
    
    Allows tenant users to login and access their data
    
    Returns:
    - Updated tenant object
    """
    try:
        tenant = await activate_tenant(session, tenant_id)
        return tenant
    except ResourceNotFoundException:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tenant with ID {tenant_id} not found"
        )


@router.post("/{tenant_id}/deactivate", response_model=TenantResponse)
async def deactivate_tenants(
    tenant_id: int,
    session: AsyncSession = Depends(get_db),
    admin: User = Depends(get_super_admin)
):
    """
    Deactivate a tenant (soft delete)
    
    SUPER ADMIN ONLY
    
    Preferred over hard delete:
    - Preserves all data
    - Can be reactivated
    - Maintains audit trail
    
    Deactivated tenants:
    - Users cannot login
    - Data remains in database
    - Can be activated again
    
    Returns:
    - Updated tenant object
    """
    try:
        tenant = await deactivate_tenant(session, tenant_id)
        return tenant
    except ResourceNotFoundException:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tenant with ID {tenant_id} not found"
        )