"""
Supplier Management Routes

Endpoints for managing suppliers within a tenant

 TENANT ISOLATION: 
- All operations are automatically scoped to current user's tenant
- Users can only see/manage suppliers in their own tenant

 AUTHORIZATION: 
- GET: All authenticated users
- POST: MANAGER or higher
- PATCH: MANAGER or higher
- DELETE: ADMIN or higher
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional

from app.core.dependencies import get_tenant_db, get_current_user, require_role
from app.core.exceptions import ResourceNotFoundException
from app.services.supplier_service import (
    create_supplier,
    get_supplier,
    get_suppliers,
    update_supplier,
    deactivate_supplier,
    activate_supplier,
    delete_supplier
)
from app.models.users import User, UserRole
from app.schemas.supplier import SupplierCreate, SupplierUpdate, SupplierResponse

router = APIRouter(prefix="/suppliers", tags=["Suppliers"])


@router.post("", response_model=SupplierResponse, status_code=status.HTTP_201_CREATED)
async def create_suppliers(
    supplier_data: SupplierCreate,
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(require_role(UserRole.MANAGER))
):
    """
    Create a new supplier
    Requires: MANAGER role or higher
    
    Tenant Isolation: Supplier created in current user's tenant only
    
    Returns: 
    - Created supplier object
    """
    try:
        supplier = await create_supplier(session, supplier_data)
        return supplier
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("", response_model=List[SupplierResponse])
async def list_suppliers(
    skip: int = Query(0, ge=0, description="Pagination offset"),
    limit: int = Query(100, ge=1, le=1000, description="Max results"),
    active_only: bool = Query(False, description="Only active suppliers"),
    search: Optional[str] = Query(None, description="Search by name"),
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(get_current_user)
):
    """
    List all suppliers in current tenant
    
    Requires:  Any authenticated user
    
    Tenant Isolation:  Only shows suppliers from current user's tenant
    
    Query Parameters:
    - skip: Pagination offset (default: 0)
    - limit: Max results (default: 100, max: 1000)
    - active_only: Filter active suppliers only
    - search: Case-insensitive name search
    
    Returns:
    - List of supplier objects
    """
    suppliers = await get_suppliers(
        session,
        skip=skip,
        limit=limit,
        active_only=active_only,
        search=search
    )
    return suppliers


@router.get("/{supplier_id}", response_model=SupplierResponse)
async def get_supplier_by_id(
    supplier_id: int,
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get a specific supplier by ID
    Requires: Any authenticated user
    
    Tenant Isolation: Can only retrieve suppliers from own tenant
    
    Returns:
    - Supplier object
    """
    supplier = await get_supplier(session, supplier_id)
    
    if not supplier:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supplier with ID {supplier_id} not found"
        )
    
    return supplier


@router.patch("/{supplier_id}", response_model=SupplierResponse)
async def update_suppliers(
    supplier_id: int,
    supplier_data: SupplierUpdate,
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(require_role(UserRole.MANAGER))
):
    """
    Update supplier details
    Requires: MANAGER role or higher
    
    Supports partial updates (PATCH) - only send fields to update
    
    Returns:
    - Updated supplier object
    """
    try:
        supplier = await update_supplier(session, supplier_id, supplier_data)
        return supplier
    except ResourceNotFoundException:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supplier with ID {supplier_id} not found"
        )


@router.delete("/{supplier_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_suppliers(
    supplier_id: int,
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(require_role(UserRole.ADMIN))
):
    """
    Delete a supplier
    Requires: ADMIN role
    
    Returns:
    - 204 No Content on success
    """
    try:
        await delete_supplier(session, supplier_id)
        return None
    except ResourceNotFoundException:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supplier with ID {supplier_id} not found"
        )


@router.post("/{supplier_id}/activate", response_model=SupplierResponse)
async def activate_suppliers(
    supplier_id: int,
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(require_role(UserRole.MANAGER))
):
    """
    Activate a supplier (set is_active=True)
    Requires: MANAGER role or higher
    
    Allows creating new products from this supplier
    
    Returns:
    - Updated supplier object
    """
    try:
        supplier = await activate_supplier(session, supplier_id)
        return supplier
    except ResourceNotFoundException:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supplier with ID {supplier_id} not found"
        )


@router.post("/{supplier_id}/deactivate", response_model=SupplierResponse)
async def deactivate_suppliers(
    supplier_id: int,
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(require_role(UserRole.MANAGER))
):
    """
    Deactivate a supplier (soft delete)
    
    Requires: MANAGER role or higher
    
    Preferred over hard delete:
    - Preserves historical data
    - Products from this supplier remain
    - Can be reactivated
    
    Returns:
    - Updated supplier object
    """
    try:
        supplier = await deactivate_supplier(session, supplier_id)
        return supplier
    except ResourceNotFoundException:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supplier with ID {supplier_id} not found"
        )