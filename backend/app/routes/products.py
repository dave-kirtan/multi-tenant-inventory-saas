"""
Product Management Routes

Endpoints for managing products within a tenant

TENANT ISOLATION:
- All operations scoped to current user's tenant
- Products linked to suppliers in same tenant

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
from app.services.product_service import (
    create_product,
    get_products,
    get_categories,
    get_product_by_sku,
    update_product,
    update_product_price,
    delete_product,
    get_product
)
from app.models.users import User, UserRole
from app.schemas.product import ProductCreate, ProductUpdate, ProductResponse

router = APIRouter(prefix="/products", tags=["Products"])


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_products(
    product_data: ProductCreate,
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(require_role(UserRole.MANAGER))
):
    """
    Create a new product
    
    Requires: MANAGER role or higher
    
    Validation:
    - SKU must be unique within tenant
    - Supplier must exist in same tenant
    - Unit price must be > 0
    
    Returns:
    - Created product object
    """
    try:
        product = await create_product(session, product_data)
        return product
    except ResourceNotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e.detail)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("", response_model=List[ProductResponse])
async def list_products(
    skip: int = Query(0, ge=0, description="Pagination offset"),
    limit: int = Query(100, ge=1, le=1000, description="Max results"),
    supplier_id: Optional[int] = Query(None, description="Filter by supplier"),
    category: Optional[str] = Query(None, description="Filter by category"),
    search: Optional[str] = Query(None, description="Search name/description"),
    min_price: Optional[float] = Query(None, ge=0, description="Minimum price"),
    max_price: Optional[float] = Query(None, ge=0, description="Maximum price"),
    include_supplier: bool = Query(False, description="Include supplier details"),
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(get_current_user)
):
    """
    List all products in current tenant with advanced filtering
    Requires: Any authenticated user
    
    Query Parameters:
    - skip: Pagination offset
    - limit: Max results (default: 100, max: 1000)
    - supplier_id: Filter by specific supplier
    - category: Filter by product category
    - search: Case-insensitive search in name and description
    - min_price: Minimum unit price filter
    - max_price: Maximum unit price filter
    - include_supplier: Include supplier details in response
    
    Returns:
    - List of product objects (optionally with supplier info)
    """
    products = await get_products(
        session,
        skip=skip,
        limit=limit,
        supplier_id=supplier_id,
        category=category,
        search=search,
        min_price=min_price,
        max_price=max_price,
        include_supplier=include_supplier
    )
    return products


@router.get("/categories", response_model=List[str])
async def list_categories(
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get all unique product categories
    Requires: Any authenticated user
    
    Use Case: Populate category filter dropdown in UI
    
    Returns:
    - List of category names
    """
    categories = await get_categories(session)
    return categories


@router.get("/sku/{sku}", response_model=ProductResponse)
async def get_products_by_sku(
    sku: str,
    include_supplier: bool = Query(False, description="Include supplier details"),
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get a product by SKU (Stock Keeping Unit)
    Requires: Any authenticated user
    
    Use Case: Barcode scanning, quick lookup
    
    Returns:
    - Product object
    """
    product = await get_product_by_sku(
        session,
        sku=sku,
        include_supplier=include_supplier
    )
    
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with SKU '{sku}' not found"
        )
    
    return product


@router.get("/{product_id}", response_model=ProductResponse)
async def get_products_by_id(
    product_id: int,
    include_supplier: bool = Query(False, description="Include supplier details"),
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get a specific product by ID
    
    Requires: Any authenticated user
    
    Returns:
    - Product object (optionally with supplier info)
    """
    product = await get_product(
        session,
        product_id=product_id,
        include_supplier=include_supplier
    )
    
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found"
        )
    
    return product


@router.patch("/{product_id}", response_model=ProductResponse)
async def update_products(
    product_id: int,
    product_data: ProductUpdate,
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(require_role(UserRole.MANAGER))
):
    """
    Update product details
    Requires: MANAGER role or higher
    
    Supports partial updates (PATCH)
    
    Returns:
    - Updated product object
    """
    try:
        product = await update_product(session, product_id, product_data)
        return product
    except ResourceNotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e.detail)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.patch("/{product_id}/price", response_model=ProductResponse)
async def update_product_prices(
    product_id: int,
    new_price: float = Query(..., gt=0, description="New unit price"),
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(require_role(UserRole.MANAGER))
):
    """
    Update product price (convenience endpoint)
    
    **Requires:** MANAGER role or higher
    
    Returns:
    - Updated product object
    """
    try:
        product = await update_product_price(session, product_id, new_price)
        return product
    except ResourceNotFoundException:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found"
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_products(
    product_id: int,
    force: bool = Query(False, description="Force delete even if inventory exists"),
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(require_role(UserRole.ADMIN))
):
    """
    Delete a product
    Requires: ADMIN role
    
    Query Parameters:
    - force: If true, delete even if inventory exists
    
    Returns:
    - 204 No Content on success
    """
    try:
        await  delete_product(session, product_id, force=force)
        return None
    except ResourceNotFoundException:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )