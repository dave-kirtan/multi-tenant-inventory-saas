"""
Inventory Management Routes

Endpoints for tracking and managing stock levels

FEATURES:   
- Stock adjustments with audit reasons
- Reserved quantity for pending orders
- Low stock alerts
- Inventory value reporting

AUTHORIZATION:   
- GET: All authenticated users
- POST/PATCH: MANAGER or higher
- Stock adjustments: MANAGER or higher
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
import traceback

from app.core.dependencies import get_tenant_db, get_current_user, require_role, get_db
from app.core.exceptions import ResourceNotFoundException
from app.services.inventory_service import (
    create_inventory,
    get_all_inventory,
    get_low_stock_items,
    get_inventory_summary,
    get_inventory_by_product,
    get_inventory,
    update_inventory,
    adjust_inventory_quantity,
    reserve_inventory,
    unreserve_inventory,
    delete_inventory
)
from app.models.users import User, UserRole
from app.schemas.inventory import (
    InventoryCreate,
    InventoryUpdate,
    InventoryResponse,
    InventoryAdjustment
)

router = APIRouter(prefix="/inventory", tags=["Inventory"])


@router.post("", response_model=InventoryResponse, status_code=status.HTTP_201_CREATED)
async def create_inventory_record(
    inventory_data: InventoryCreate,
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(require_role(UserRole.MANAGER))
):
    """
    Create inventory record for a product
    Requires: MANAGER role or higher
    
    Business Rule: One inventory record per product
    
    Returns:   
    - Created inventory object
    """
    try:
        inventory = await create_inventory(session, inventory_data)
        return inventory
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


@router.get("", response_model=List[InventoryResponse])
async def list_inventory(
    skip: int = Query(0, ge=0, description="Pagination offset"),
    limit: int = Query(100, ge=1, le=1000, description="Max results"),
    warehouse: Optional[str] = Query(None, description="Filter by warehouse"),
    low_stock_only: bool = Query(False, description="Only show low stock items"),
    include_product: bool = Query(True, description="Include product details"),
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(get_current_user)
):
    """
    List all inventory records with filtering
    Requires:    Any authenticated user
    
    Query Parameters:   
    - skip: Pagination offset
    - limit: Max results
    - warehouse: Filter by warehouse location
    - low_stock_only: Only items below reorder point
    - include_product: Include product details in response
    
    Returns:   
    - List of inventory objects
    """
    inventory_list = await get_all_inventory(
        session,
        skip=skip,
        limit=limit,
        warehouse=warehouse,
        low_stock_only=low_stock_only,
        include_product=include_product
    )
    return inventory_list


@router.get("/low-stock", response_model=List[InventoryResponse])
async def find_low_stock_items(
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get all items that need reordering
    Requires: Any authenticated user
    
    Use Case: Dashboard alerts, reorder notifications
    
    Returns:   
    - List of inventory items below reorder point
    
    Automatically includes product details   
    """
    low_stock = await get_low_stock_items(session, include_product=True)
    return low_stock


@router.get("/summary")
async def get_inventory_summaries(
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get inventory statistics summary
    Requires:    Any authenticated user
    Use Case:    Dashboard KPIs, reporting
    """
    summary = await get_inventory_summary(session)
    return summary


@router.get("/product/{product_id}", response_model=InventoryResponse)
async def get_inventory_by_products(
    product_id: int,
    include_product: bool = Query(True, description="Include product details"),
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get inventory record for a specific product
    Requires: Any authenticated user
    
    Returns:   
    - Inventory object for the product
    
    Use Case:    Product detail page, stock check
    """
    inventory = await get_inventory_by_product(
        session,
        product_id=product_id,
        include_product=include_product
    )
    
    if not inventory:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Inventory record for product {product_id} not found"
        )
    
    return inventory


@router.get("/{inventory_id}", response_model=InventoryResponse)
async def get_inventories(
    inventory_id: int,
    include_product: bool = Query(True, description="Include product details"),
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get a specific inventory record by ID
    Requires:    Any authenticated user
    
    Returns:   
    - Inventory object
    """
    inventory = await get_inventory(
        session,
        inventory_id=inventory_id,
        include_product=include_product
    )
    
    if not inventory:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Inventory with ID {inventory_id} not found"
        )
    
    return inventory


@router.patch("/{inventory_id}", response_model=InventoryResponse)
async def update_inventory_settings(
    inventory_id: int,
    inventory_data: InventoryUpdate,
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(require_role(UserRole.MANAGER))
):
    """
    Update inventory settings (thresholds, location)
    Requires:    MANAGER role or higher
       
    Returns:   
    - Updated inventory object
    """
    try:
        inventory = await update_inventory(session, inventory_id, inventory_data)
        return inventory
    except ResourceNotFoundException:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Inventory with ID {inventory_id} not found"
        )


@router.post("/adjust", response_model=InventoryResponse)
async def adjust_inventory(
    adjustment: InventoryAdjustment,
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(require_role(UserRole.MANAGER))
):
    """
    Adjust inventory quantity (add or remove stock)
    Requires: MANAGER role or higher  
    
    Returns:   
    - Updated inventory object
    """
    try:
        inventory = await adjust_inventory_quantity(session, adjustment)
    except ResourceNotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e.detail)
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

    # Guard: ensure we never return None to FastAPI's response_model serializer
    if inventory is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inventory record could not be retrieved after adjustment"
        )
    
    # Fire a background low-stock check after every adjustment.
    # Non-blocking — returns immediately. If Redis is unavailable
    # the import fails gracefully (task simply doesn't run).
    try:
        from app.tasks.inventory import check_low_stock_alerts
        from sqlalchemy import text as sql_text

        # Fetch tenant info for the task — uses public schema session
        async for pub_session in __import__(
            'app.core.database', fromlist=['db']
        ).db.session():
            result = await pub_session.execute(sql_text(
                "SELECT schema_name, name FROM public.tenants WHERE id = :tid"
            ), {"tid": current_user.tenant_id})
            tenant = result.fetchone()
            if tenant:
                check_low_stock_alerts.apply_async(
                    kwargs={
                        "tenant_schema": tenant.schema_name,
                        "tenant_name": tenant.name,
                    },
                    queue="high",
                )
            break
    except Exception:
        pass  # Redis unavailable — degrade gracefully, don't fail the API call
        
    return inventory
            
@router.post("/reserve", response_model=InventoryResponse)
async def reserve_stock(
    product_id: int = Query(..., description="Product to reserve"),
    quantity: int = Query(..., gt=0, description="Quantity to reserve"),
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(require_role(UserRole.MANAGER))
):
    """
    Reserve inventory for pending orders
    
    Requires: MANAGER role or higher
    
    Use Case:   
    1. Customer places order
    2. System reserves inventory
    3. Order fulfilled → remove from stock and unreserve
    4. Order cancelled → unreserve
    
    Returns:   
    - Updated inventory object with increased reserved_quantity
    """
    try:
        inventory = await reserve_inventory(session, product_id, quantity)
        return inventory

    except ResourceNotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e.detail)
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.post("/unreserve", response_model=InventoryResponse)
async def unreserve_stock(
    product_id: int = Query(..., description="Product to unreserve"),
    quantity: int = Query(..., gt=0, description="Quantity to unreserve"),
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(require_role(UserRole.MANAGER))
):
    """
    Release reserved inventory (e.g., order cancelled)
    Requires:    MANAGER role or higher
    
    Returns:   
    - Updated inventory object with decreased reserved_quantity
    """
    try:
        inventory = await unreserve_inventory(session, product_id, quantity)
        return inventory
    except ResourceNotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e.detail)
        )


@router.delete("/{inventory_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_inventory(
    inventory_id: int,
    session: AsyncSession = Depends(get_tenant_db),
    current_user: User = Depends(require_role(UserRole.ADMIN))
):
    """
    Delete an inventory record
    Requires:    ADMIN role
    
    Returns:   
    - 204 No Content on success
    """
    try:
        await delete_inventory(session, inventory_id)
        return None
    except ResourceNotFoundException:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Inventory with ID {inventory_id} not found"
        )