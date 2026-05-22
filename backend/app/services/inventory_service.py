"""
CRUD Operations for Inventory Management

BUSINESS LOGIC:
- Track stock levels per product
- Support stock adjustments (add/remove inventory)
- Reserved quantity for pending orders
- Reorder alerts when stock is low

ADVANCED FEATURES:
- Batch adjustments
- Stock history (future: audit trail)
- Low stock alerts
"""

from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy import func, and_
from datetime import datetime, timezone

from app.models.inventory import Inventory
from app.models.product import Product
from app.schemas.inventory import (
    InventoryCreate,
    InventoryUpdate,
    InventoryAdjustment
)
from app.core.exceptions import ResourceNotFoundException

async def _fetch_inventory(session: AsyncSession, inventory_id: int) -> Inventory:
    """
    Internal helper: re-fetch inventory with product AND supplier eagerly loaded.

    Called after writes so the returned object is always safe for Pydantic
    serialization (no lazy-load MissingGreenlet errors).
    """
    inv_id = int(inventory_id)

    result = await session.execute(
        select(Inventory)
        .options(
            selectinload(Inventory.product).selectinload(Product.supplier)
        )
        .where(Inventory.id == inv_id)
    )
    return result.scalar_one_or_none()

async def create_inventory(
    session: AsyncSession,
    inventory_data: InventoryCreate
) -> Inventory:
    """
    Create a new inventory record
    
    Args:
        session: Tenant-scoped database session
        inventory_data: InventoryCreate schema
    
    Returns:
        Created Inventory object
    
    Raises:
        ResourceNotFoundException: If product doesn't exist
        Exception: If inventory already exists for this product
    
    BUSINESS RULE: One inventory record per product
    """
    # Verify product exists
    product_result = await session.execute(
        select(Product).where(Product.id == inventory_data.product_id)
    )
    product = product_result.scalar_one_or_none()
    
    if not product:
        raise ResourceNotFoundException("Product", inventory_data.product_id)
    
    # Check if inventory already exists for this product
    existing = await get_inventory_by_product(session, inventory_data.product_id)
    if existing:
        raise Exception(f"Inventory already exists for product {inventory_data.product_id}")
    
    # Create inventory
    inventory = Inventory(**inventory_data.model_dump())
    
    session.add(inventory)
    await session.commit()
    return await _fetch_inventory(session, inventory.id)


async def get_inventory(
    session: AsyncSession,
    inventory_id: int,
    include_product: bool = False
) -> Optional[Inventory]:
    """
    Get a single inventory record by ID
    
    Args:
        session: Tenant-scoped database session
        inventory_id: Inventory's ID
        include_product: If True, eagerly load product relationship
    
    Returns:
        Inventory object or None
    """
    query = select(Inventory).where(Inventory.id == inventory_id)
    
    if include_product:
        query = query.options(selectinload(Inventory.product))
    
    result = await session.execute(query)
    return result.scalar_one_or_none()


async def get_inventory_by_product(
    session: AsyncSession,
    product_id: int,
    include_product: bool = False
) -> Optional[Inventory]:
    """
    Get inventory record for a specific product
    
    Args:
        session: Tenant-scoped database session
        product_id: Product's ID
        include_product: If True, eagerly load product
    
    Returns:
        Inventory object or None
    """
    query = select(Inventory).where(Inventory.product_id == product_id)
    
    if include_product:
        query = query.options(selectinload(Inventory.product))
    
    result = await session.execute(query)
    return result.scalar_one_or_none()


async def get_all_inventory(
    session: AsyncSession,
    skip: int = 0,
    limit: int = 100,
    warehouse: Optional[str] = None,
    low_stock_only: bool = False,
    include_product: bool = False
) -> List[Inventory]:
    """
    Get all inventory records with filtering
    
    Args:
        session: Tenant-scoped database session
        skip: Pagination offset
        limit: Maximum results
        warehouse: Filter by warehouse location
        low_stock_only: If True, only return items below reorder point
        include_product: If True, eagerly load product relationship
    
    Returns:
        List of Inventory objects
    """
    query = select(Inventory)
    
    # Filter by warehouse
    if warehouse:
        query = query.where(Inventory.warehouse_location == warehouse)
    
    # Filter by low stock (quantity <= reorder_point)
    if low_stock_only:
        query = query.where(
            Inventory.quantity - Inventory.reserved_quantity <= Inventory.reorder_point
        )
    
    # Eager load product if requested
    if include_product:
        query = query.options(selectinload(Inventory.product))
    
    # Order by quantity (lowest first)
    query = query.order_by(Inventory.quantity)
    
    # Pagination
    query = query.offset(skip).limit(limit)
    
    result = await session.execute(query)
    return result.scalars().all()


async def get_low_stock_items(
    session: AsyncSession,
    include_product: bool = True
) -> List[Inventory]:
    """
    Get all items that need reordering
    
    Convenience function for alerts/dashboards
    
    Args:
        session: Tenant-scoped database session
        include_product: If True, include product details
    
    Returns:
        List of Inventory objects below reorder point
    """
    return await get_all_inventory(
        session,
        low_stock_only=True,
        include_product=include_product,
        limit=1000  # Get all low stock items
    )


async def update_inventory(
    session: AsyncSession,
    inventory_id: int,
    inventory_data: InventoryUpdate
) -> Inventory:
    """
    Update inventory settings
    
    This updates thresholds and settings, not stock levels
    Use adjust_inventory_quantity() to change stock levels
    
    Args:
        session: Tenant-scoped database session
        inventory_id: Inventory ID to update
        inventory_data: InventoryUpdate schema
    
    Returns:
        Updated Inventory object
    
    Raises:
        ResourceNotFoundException: If inventory doesn't exist
    """
    inventory = await get_inventory(session, inventory_id)
    
    if not inventory:
        raise ResourceNotFoundException("Inventory", inventory_id)
    
    # Get only provided fields
    update_data = inventory_data.model_dump(exclude_unset=True)
    
    # Apply updates
    for field, value in update_data.items():
        setattr(inventory, field, value)
    
    await session.commit()
    return await _fetch_inventory(session, inventory.id)


async def adjust_inventory_quantity(
    session: AsyncSession,
    adjustment: InventoryAdjustment
) -> Inventory:
    """
    Adjust inventory quantity (add or remove stock)
    
    This is the PRIMARY way to change stock levels
    
    Args:
        session: Tenant-scoped database session
        adjustment: InventoryAdjustment schema with:
            - product_id: Which product
            - quantity_change: +10 to add, -5 to remove
            - reason: Why this happened
    
    Returns:
        Updated Inventory object
    
    Raises:
        ResourceNotFoundException: If product/inventory doesn't exist
        ValueError: If adjustment would result in negative quantity
    """
    # Get inventory record
    inventory = await get_inventory_by_product(session, adjustment.product_id)
    
    if not inventory:
        raise ResourceNotFoundException(
            "Inventory",
            f"for product {adjustment.product_id}"
        )
    
    # Calculate new quantity
    new_quantity = inventory.quantity + adjustment.quantity_change
    
    # Prevent negative quantity
    if new_quantity < 0:
        raise ValueError(
            f"Insufficient stock. Current: {inventory.quantity}, "
            f"Requested change: {adjustment.quantity_change}"
        )
    
    # Update quantity
    inventory.quantity = new_quantity
    
    # If adding stock, update last_restocked_at
    if adjustment.quantity_change > 0:
        inventory.last_restocked_at = datetime.now(timezone.utc)
    
    await session.commit()
    return await _fetch_inventory(session, inventory.id)


async def reserve_inventory(
    session: AsyncSession,
    product_id: int,
    quantity: int
) -> Inventory:
    """
    Reserve inventory for pending orders
    
    Reserved quantity is not available for sale but still counted as stock
    
    Args:
        session: Tenant-scoped database session
        product_id: Product to reserve
        quantity: Amount to reserve
    
    Returns:
        Updated Inventory object
    
    Raises:
        ValueError: If not enough available stock
    
    BUSINESS FLOW:
    1. Customer places order
    2. System reserves inventory
    3. Order fulfilled → reserved becomes actual removal
    4. Order cancelled → unreserve inventory
    """
    inventory = await get_inventory_by_product(session, product_id)
    
    if not inventory:
        raise ResourceNotFoundException("Inventory", f"for product {product_id}")
    
    # Check if enough available stock
    available = inventory.quantity - inventory.reserved_quantity
    
    if available < quantity:
        raise ValueError(
            f"Insufficient available stock. Available: {available}, "
            f"Requested: {quantity}"
        )
    
    # Reserve the quantity
    inventory.reserved_quantity += quantity
    
    await session.commit()
    return await _fetch_inventory(session, inventory.id)


async def unreserve_inventory(
    session: AsyncSession,
    product_id: int,
    quantity: int
) -> Inventory:
    """
    Release reserved inventory (e.g., order cancelled)
    
    Args:
        session: Tenant-scoped database session
        product_id: Product to unreserve
        quantity: Amount to unreserve
    
    Returns:
        Updated Inventory object
    """
    inventory = await get_inventory_by_product(session, product_id)
    
    if not inventory:
        raise ResourceNotFoundException("Inventory", f"for product {product_id}")
    
    # Unreserve (but don't go negative)
    inventory.reserved_quantity = max(0, inventory.reserved_quantity - quantity)
    
    await session.commit()
    return await _fetch_inventory(session, inventory.id)


async def delete_inventory(
    session: AsyncSession,
    inventory_id: int
) -> bool:
    """
    Delete an inventory record
     
    Args:
        session: Tenant-scoped database session
        inventory_id: Inventory ID to delete
    
    Returns:
        True if deleted successfully
    
    Raises:
        ResourceNotFoundException: If inventory doesn't exist
    """
    inventory = await get_inventory(session, inventory_id)
    
    if not inventory:
        raise ResourceNotFoundException("Inventory", inventory_id)
    
    await session.delete(inventory)
    await session.commit()
    
    return True


async def get_total_inventory_value(session: AsyncSession) -> float:
    """
    Calculate total inventory value
    
    Value = sum(quantity × unit_price) for all products
    
    Args:
        session: Tenant-scoped database session
    
    Returns:
        Total inventory value in default currency
    
    USE CASE: Financial reporting, KPIs
    """
    result = await session.execute(
        select(
            func.sum(Inventory.quantity * Product.unit_price)
        ).join(Product, Inventory.product_id == Product.id)
    )
    
    total = result.scalar()
    return total or 0.0


async def get_inventory_summary(session: AsyncSession) -> dict:
    """
    Get inventory statistics
    
    Returns:
        Dictionary with:
        - total_items: Count of different products
        - total_quantity: Total units in stock
        - total_value: Total monetary value
        - low_stock_count: Items below reorder point
    
    USE CASE: Dashboard widgets
    """
    # Total items
    total_items = await session.scalar(select(func.count(Inventory.id)))
    
    # Total quantity
    total_quantity = await session.scalar(select(func.sum(Inventory.quantity)))
    
    # Total value
    total_value = await get_total_inventory_value(session)
    
    # Low stock count
    low_stock = await session.scalar(
        select(func.count(Inventory.id)).where(
            Inventory.quantity - Inventory.reserved_quantity <= Inventory.reorder_point
        )
    )
    
    return {
        "total_items": total_items or 0,
        "total_quantity": total_quantity or 0,
        "total_value": round(total_value, 2),
        "low_stock_count": low_stock or 0
    }