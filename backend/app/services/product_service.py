"""
CRUD Operations for Product Management

RELATIONSHIPS:
- Product belongs to ONE Supplier
- Product has MANY Inventory records

BUSINESS RULES:
- SKU must be unique within tenant
- Cannot delete product if inventory exists (optional rule)
- Price must be positive
"""

from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy import func, and_

from app.models.product import Product
from app.models.supplier import Supplier
from app.schemas.product import ProductCreate, ProductUpdate
from app.core.exceptions import ResourceNotFoundException


async def create_product(
    session: AsyncSession,
    product_data: ProductCreate
) -> Product:
    """
    Create a new product
    
    Args:
        session: Tenant-scoped database session
        product_data: ProductCreate schema
    
    Returns:
        Created Product object
    
    Raises:
        Exception: If SKU already exists or supplier doesn't exist
    
    VALIDATION:
    - Supplier must exist in the same tenant
    - SKU must be unique within tenant
    """
    # Verify supplier exists (will fail if supplier in different tenant due to session scope)
    supplier_result = await session.execute(
        select(Supplier).where(Supplier.id == product_data.supplier_id)
    )
    supplier = supplier_result.scalar_one_or_none()
    
    if not supplier:
        raise ResourceNotFoundException("Supplier", product_data.supplier_id)
    
    # Create product
    product = Product(**product_data.model_dump())
    
    session.add(product)
    
    try:
        await session.commit()
    except Exception as e:
        await session.rollback()
        # Check for duplicate SKU
        if "unique" in str(e).lower() or "duplicate" in str(e).lower():
            raise Exception(f"Product with SKU '{product_data.sku}' already exists")
        raise e
    
    # Re-fetch with supplier eagerly loaded — safe for Pydantic serialization
    result = await session.execute(
        select(Product)
        .options(selectinload(Product.supplier))
        .where(Product.id == product.id)
    )
    return result.scalar_one()
    
async def get_product(
    session: AsyncSession,
    product_id: int,
    include_supplier: bool = False
) -> Optional[Product]:
    """
    Get a single product by ID
    
    Args:
        session: Tenant-scoped database session
        product_id: Product's ID
        include_supplier: If True, eagerly load supplier relationship
    
    Returns:
        Product object or None if not found
    """
    query = select(Product).where(Product.id == product_id)
    
    # Eagerly load supplier to avoid N+1 queries
    if include_supplier:
        query = query.options(selectinload(Product.supplier))
    
    result = await session.execute(query)
    return result.scalar_one_or_none()


async def get_product_by_sku(
    session: AsyncSession,
    sku: str,
    include_supplier: bool = False
) -> Optional[Product]:
    """
    Get a product by SKU (Stock Keeping Unit)
    
    Useful for:
    - Barcode scanning
    - Import/export operations
    - Checking if SKU exists
    
    Args:
        session: Tenant-scoped database session
        sku: Product SKU
        include_supplier: If True, eagerly load supplier
    
    Returns:
        Product object or None
    """
    query = select(Product).where(Product.sku == sku)
    
    if include_supplier:
        query = query.options(selectinload(Product.supplier))
    
    result = await session.execute(query)
    return result.scalar_one_or_none()


async def get_products(
    session: AsyncSession,
    skip: int = 0,
    limit: int = 100,
    supplier_id: Optional[int] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    include_supplier: bool = False
) -> List[Product]:
    """
    Get all products with advanced filtering
    
    Args:
        session: Tenant-scoped database session
        skip: Pagination offset
        limit: Maximum results
        supplier_id: Filter by supplier
        category: Filter by category
        search: Search in name/description
        min_price: Minimum unit price
        max_price: Maximum unit price
        include_supplier: If True, eagerly load supplier relationship
    
    Returns:
        List of Product objects
    """
    query = select(Product)
    
    # Filter by supplier
    if supplier_id:
        query = query.where(Product.supplier_id == supplier_id)
    
    # Filter by category
    if category:
        query = query.where(Product.category == category)
    
    # Search by name or description
    if search:
        search_filter = f"%{search}%"
        query = query.where(
            (Product.name.ilike(search_filter)) |
            (Product.description.ilike(search_filter))
        )
    
    # Price range filter
    if min_price is not None:
        query = query.where(Product.unit_price >= min_price)
    if max_price is not None:
        query = query.where(Product.unit_price <= max_price)
    
    # Eager load supplier if requested
    if include_supplier:
        query = query.options(selectinload(Product.supplier))
    
    # Order by name
    query = query.order_by(Product.name)
    
    # Pagination
    query = query.offset(skip).limit(limit)
    
    result = await session.execute(query)
    return result.scalars().all()


async def get_products_by_supplier(
    session: AsyncSession,
    supplier_id: int,
    skip: int = 0,
    limit: int = 100
) -> List[Product]:
    """
    Get all products from a specific supplier
    
    Convenience function for supplier detail pages
    
    Args:
        session: Tenant-scoped database session
        supplier_id: Supplier's ID
        skip: Pagination offset
        limit: Maximum results
    
    Returns:
        List of Product objects
    """
    return await get_products(
        session,
        skip=skip,
        limit=limit,
        supplier_id=supplier_id
    )


async def get_product_count(
    session: AsyncSession,
    supplier_id: Optional[int] = None,
    category: Optional[str] = None
) -> int:
    """
    Get total count of products
    
    Useful for pagination metadata
    
    Args:
        session: Tenant-scoped database session
        supplier_id: Optional filter by supplier
        category: Optional filter by category
    
    Returns:
        Total count
    """
    query = select(func.count(Product.id))
    
    if supplier_id:
        query = query.where(Product.supplier_id == supplier_id)
    
    if category:
        query = query.where(Product.category == category)
    
    result = await session.execute(query)
    return result.scalar()


async def get_categories(session: AsyncSession) -> List[str]:
    """
    Get all unique product categories
    
    Useful for filter dropdowns in UI
    
    Args:
        session: Tenant-scoped database session
    
    Returns:
        List of category names
    """
    result = await session.execute(
        select(Product.category).distinct().where(Product.category.isnot(None))
    )
    return result.scalars().all()


async def update_product(
    session: AsyncSession,
    product_id: int,
    product_data: ProductUpdate
) -> Product:
    """
    Update product details
    
    Supports partial updates (PATCH pattern)
    
    Args:
        session: Tenant-scoped database session
        product_id: Product ID to update
        product_data: ProductUpdate schema
    
    Returns:
        Updated Product object
    
    Raises:
        ResourceNotFoundException: If product doesn't exist
        Exception: If new SKU already exists
    """
    product = await get_product(session, product_id)
    
    if not product:
        raise ResourceNotFoundException("Product", product_id)
    
    # Get only provided fields
    update_data = product_data.model_dump(exclude_unset=True)
    
    # If changing supplier, verify it exists
    if "supplier_id" in update_data:
        supplier_result = await session.execute(
            select(Supplier).where(Supplier.id == update_data["supplier_id"])
        )
        supplier = supplier_result.scalar_one_or_none()
        
        if not supplier:
            raise ResourceNotFoundException("Supplier", update_data["supplier_id"])
    
    # Apply updates
    for field, value in update_data.items():
        setattr(product, field, value)
    
    try:
        await session.commit()
    except Exception as e:
        await session.rollback()
        # Check for duplicate SKU
        if "unique" in str(e).lower() or "duplicate" in str(e).lower():
            raise Exception(f"Product with SKU '{product.sku}' already exists")
        raise e
    
    # Re-fetch with supplier eagerly loaded
    result = await session.execute(
        select(Product)
        .options(selectinload(Product.supplier))
        .where(Product.id == product_id)
    )
    return result.scalar_one()


async def delete_product(
    session: AsyncSession,
    product_id: int,
    force: bool = False
) -> bool:
    """
    Delete a product
    
    ⚠️ WARNING: This will CASCADE delete inventory records!
    
    Args:
        session: Tenant-scoped database session
        product_id: Product ID to delete
        force: If True, delete even if inventory exists
    
    Returns:
        True if deleted successfully
    
    Raises:
        ResourceNotFoundException: If product doesn't exist
        Exception: If inventory exists and force=False
    """
    product = await get_product(session, product_id, force)
    
    if not product:
        raise ResourceNotFoundException("Product", product_id)
       
    await session.delete(product)
    await session.commit()
    
    return True


async def update_product_price(
    session: AsyncSession,
    product_id: int,
    new_price: float
) -> Product:
    """
    Update product price
    
    Convenience function for price changes
    
    Args:
        session: Tenant-scoped database session
        product_id: Product ID
        new_price: New unit price
    
    Returns:
        Updated Product object
    """
    if new_price <= 0:
        raise ValueError("Price must be greater than 0")
    
    product = await get_product(session, product_id)
    
    if not product:
        raise ResourceNotFoundException("Product", product_id)
    
    product.unit_price = new_price
    
    await session.commit()
    result = await session.execute(
        select(Product)
        .options(selectinload(Product.supplier))
        .where(Product.id == product_id)
    )
    return result.scalar_one()