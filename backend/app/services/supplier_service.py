"""
CRUD Operations for Supplier Management

TENANT ISOLATION:
All operations use tenant-scoped database sessions.
Users can ONLY access suppliers in their own tenant's schema.
"""

from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func

from app.models.supplier import Supplier
from app.schemas.supplier import SupplierCreate, SupplierUpdate
from app.core.exceptions import ResourceNotFoundException

async def create_supplier(
    session: AsyncSession,
    supplier_data: SupplierCreate
) -> Supplier:
    """
    Create a new supplier
    
    Args:
        session: Tenant-scoped database session (via get_tenant_db)
        supplier_data: SupplierCreate schema
    
    Returns:
        Created Supplier object
    """
    supplier = Supplier(**supplier_data.model_dump())
    
    session.add(supplier)
    await session.commit()
    await session.refresh(supplier)
    
    return supplier


async def get_supplier(
    session: AsyncSession,
    supplier_id: int
) -> Optional[Supplier]:
    """
    Get a single supplier by ID
    
    Args:
        session: Tenant-scoped database session
        supplier_id: Supplier's ID
    
    Returns:
        Supplier object or None if not found
    """
    result = await session.execute(
        select(Supplier).where(Supplier.id == supplier_id)
    )
    return result.scalar_one_or_none()


async def get_suppliers(
    session: AsyncSession,
    skip: int = 0,
    limit: int = 100,
    active_only: bool = False,
    search: Optional[str] = None
) -> List[Supplier]:
    """
    Get all suppliers with optional filtering
    
    Args:
        session: Tenant-scoped database session
        skip: Pagination offset
        limit: Maximum results
        active_only: If True, only return active suppliers
        search: Optional search term for supplier name
    
    Returns:
        List of Supplier objects
    """
    query = select(Supplier)
    
    # Filter by active status
    if active_only:
        query = query.where(Supplier.is_active == True)
    
    # Search by name (case-insensitive)
    if search:
        query = query.where(Supplier.name.ilike(f"%{search}%"))
    
    # Order by name
    query = query.order_by(Supplier.name)
    
    # Pagination
    query = query.offset(skip).limit(limit)
    
    result = await session.execute(query)
    return result.scalars().all()


async def get_supplier_count(
    session: AsyncSession,
    active_only: bool = False
) -> int:
    """
    Get total count of suppliers
    
    Useful for pagination metadata
    
    Args:
        session: Tenant-scoped database session
        active_only: If True, only count active suppliers
    
    Returns:
        Total count
    """
    query = select(func.count(Supplier.id))
    
    if active_only:
        query = query.where(Supplier.is_active == True)
    
    result = await session.execute(query)
    return result.scalar()


async def update_supplier(
    session: AsyncSession,
    supplier_id: int,
    supplier_data: SupplierUpdate
) -> Supplier:
    """
    Update supplier details
    
    Supports partial updates (PATCH pattern)
    Only provided fields will be updated
    
    Args:
        session: Tenant-scoped database session
        supplier_id: Supplier ID to update
        supplier_data: SupplierUpdate schema with fields to update
    
    Returns:
        Updated Supplier object
    
    Raises:
        ResourceNotFoundException: If supplier doesn't exist (in this tenant)
    """
    supplier = await get_supplier(session, supplier_id)
    
    if not supplier:
        raise ResourceNotFoundException("Supplier", supplier_id)
    
    # Get only the fields that were actually provided
    update_data = supplier_data.model_dump(exclude_unset=True)
    
    # Apply updates
    for field, value in update_data.items():
        setattr(supplier, field, value)
    
    await session.commit()
    await session.refresh(supplier)
    
    return supplier


async def delete_supplier(
    session: AsyncSession,
    supplier_id: int
) -> bool:
    """
    Delete a supplier
    
    Args:
        session: Tenant-scoped database session
        supplier_id: Supplier ID to delete
    
    Returns:
        True if deleted successfully
    
    Raises:
        ResourceNotFoundException: If supplier doesn't exist
    """
    supplier = await get_supplier(session, supplier_id)
    
    if not supplier:
        raise ResourceNotFoundException("Supplier", supplier_id)
    
    await session.delete(supplier)
    await session.commit()
    
    return True


async def activate_supplier(
    session: AsyncSession,
    supplier_id: int
) -> Supplier:
    """
    Activate a supplier (set is_active=True)
    
    Args:
        session: Tenant-scoped database session
        supplier_id: Supplier ID to activate
    
    Returns:
        Updated Supplier object
    """
    supplier = await get_supplier(session, supplier_id)
    
    if not supplier:
        raise ResourceNotFoundException("Supplier", supplier_id)
    
    supplier.is_active = True
    
    await session.commit()
    await session.refresh(supplier)
    
    return supplier


async def deactivate_supplier(
    session: AsyncSession,
    supplier_id: int
) -> Supplier:
    """
    Deactivate a supplier (soft delete)
    
    Preferred over hard delete - preserves data integrity
    
    Args:
        session: Tenant-scoped database session
        supplier_id: Supplier ID to deactivate
    
    Returns:
        Updated Supplier object
    """
    supplier = await get_supplier(session, supplier_id)
    
    if not supplier:
        raise ResourceNotFoundException("Supplier", supplier_id)
    
    supplier.is_active = False
    
    await session.commit()
    await session.refresh(supplier)
    
    return supplier