"""
CRUD services for Tenant (organizations):

1. Create a tenant for organization
2. Retrieve tenant information by id, name
3. Update tenant details as per need
4. Remove a tenant (soft/hard delete)
5. Create schema for tenant
6. Create tables for tenant

Tenant creation also creates PostgreSQL schema + tables
"""

from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import text, delete
import re

from app.models.tenants import Tenant
from app.schemas.tenants import TenantCreate, TenantUpdate
from app.core.exceptions import (
    ResourceNotFoundException,
    AlreadyExistingResource
)


def _sanitize_schema_name(name: str) -> str:
    """
    Convert tenant name to safe PostgreSQL schema name
    
    Rules:
    - Lowercase
    - Replace spaces and special chars with underscore
    - Prefix with "tenant_"
    - Max 63 characters (PostgreSQL limit)
    
    Examples:
        "Acme Corp" → "tenant_acme_corp"
        "ABC-Company!" → "tenant_abc_company"
    
    SECURITY: Prevents SQL injection via schema names
    """
    # Remove special characters, keep alphanumeric and spaces
    clean = re.sub(r'[^a-zA-Z0-9\s]', '', name)
    # Replace spaces with underscores, lowercase
    clean = clean.replace(' ', '_').lower()
    # Add prefix
    schema_name = f"tenant_{clean}"
    # Truncate to PostgreSQL's 63 char limit
    return schema_name[:63]


async def create_tenant_schema(session: AsyncSession, schema_name: str) -> None:
    """
    Create a new PostgreSQL schema for the tenant
    
    Args:
        session: Database session (must be public schema)
        schema_name: Name of schema to create (e.g., "tenant_acme")
    
    SECURITY: Schema name is sanitized to prevent SQL injection
    """
    # Create the schema
    await session.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema_name}"'))
    
    # Grant usage permissions
    await session.execute(text(f'GRANT USAGE ON SCHEMA "{schema_name}" TO CURRENT_USER'))
    
    await session.commit()


async def create_tenant_tables(session: AsyncSession, schema_name: str) -> None:
    """
    Create tables in the tenant's schema
    
    Tables created:
    - suppliers
    - products  
    - inventory
    
    Args:
        session: Database session
        schema_name: Schema to create tables in
    """
    # Suppliers table
    await session.execute(text(f"""
        CREATE TABLE IF NOT EXISTS "{schema_name}".suppliers (
            id SERIAL PRIMARY KEY,
            name VARCHAR(200) NOT NULL,
            contact_person VARCHAR(100),
            email VARCHAR(255),
            phone VARCHAR(20),
            address TEXT,
            tax_id VARCHAR(50),
            payment_terms VARCHAR(100),
            is_active BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP WITH TIME ZONE
        )
    """))
    
    # Products table
    await session.execute(text(f"""
        CREATE TABLE IF NOT EXISTS "{schema_name}".products (
            id SERIAL PRIMARY KEY,
            sku VARCHAR(50) UNIQUE NOT NULL,
            name VARCHAR(200) NOT NULL,
            description TEXT,
            category VARCHAR(100),
            unit_price FLOAT NOT NULL,
            currency VARCHAR(3) DEFAULT 'USD',
            weight FLOAT,
            dimensions VARCHAR(50),
            supplier_id INTEGER NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP WITH TIME ZONE,
            FOREIGN KEY (supplier_id) REFERENCES "{schema_name}".suppliers(id) ON DELETE CASCADE
        )
    """))
    
    # Inventory table
    await session.execute(text(f"""
        CREATE TABLE IF NOT EXISTS "{schema_name}".inventory (
            id SERIAL PRIMARY KEY,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 0,
            reserved_quantity INTEGER DEFAULT 0,
            warehouse_location VARCHAR(100) DEFAULT 'Main Warehouse',
            min_stock_level INTEGER DEFAULT 10,
            max_stock_level INTEGER DEFAULT 1000,
            reorder_point INTEGER DEFAULT 20,
            last_restocked_at TIMESTAMP WITH TIME ZONE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP WITH TIME ZONE,
            FOREIGN KEY (product_id) REFERENCES "{schema_name}".products(id) ON DELETE CASCADE
        )
    """))
    
    # Create indexes for performance
    await session.execute(text(f'CREATE INDEX IF NOT EXISTS idx_suppliers_name ON "{schema_name}".suppliers(name)'))
    await session.execute(text(f'CREATE INDEX IF NOT EXISTS idx_products_sku ON "{schema_name}".products(sku)'))
    await session.execute(text(f'CREATE INDEX IF NOT EXISTS idx_products_supplier ON "{schema_name}".products(supplier_id)'))
    await session.execute(text(f'CREATE INDEX IF NOT EXISTS idx_inventory_product ON "{schema_name}".inventory(product_id)'))
    
    await session.commit()


async def create_tenant(session: AsyncSession, tenant_data: TenantCreate) -> Tenant:
    """
    Create a new tenant with its own schema.

    Steps:
    1. Check name uniqueness
    2. Generate schema name
    3. Insert Tenant row (flush to get the id)
    4. CREATE SCHEMA in PostgreSQL
    5. Run all tenant migrations via migrate_schema()
       — this replaces the old inline CREATE TABLE SQL

    Using migrate_schema() here means that when you add a future
    migration (e.g., "0002_add_product_barcode") to TENANT_MIGRATIONS,
    every NEW tenant automatically gets it on creation.
    Existing tenants pick it up next time migrate_tenant --all runs.
    """
    from app.scripts.migrate_tenant import migrate_schema
    
    # Check if tenant with this name already exists
    existing = await get_tenant_by_name_exact(session, tenant_data.name)
    if existing:
        raise AlreadyExistingResource("Tenant", tenant_data.name)
    
    # Generate schema name
    schema_name = _sanitize_schema_name(tenant_data.name)
    
    # Create tenant record
    tenant = Tenant(
        name=tenant_data.name,
        schema_name=schema_name,
        plan=tenant_data.plan if hasattr(tenant_data, 'plan') else "free",
        is_active=tenant_data.is_active if hasattr(tenant_data, 'is_active') else True
    )
    
    session.add(tenant)
    
    try:
        await session.flush()  # Get the tenant.id without committing
        
        # Create schema and tables
        await create_tenant_schema(session, schema_name)
        # Apply all tenant migrations (creates suppliers, products, inventory + indexes)
        await migrate_schema(session, schema_name)
        
        # Commit everything
        await session.commit()
        await session.refresh(tenant)
        
        return tenant
    
    except Exception as e:
        # Rollback on failure
        await session.rollback()
        raise Exception(f"Failed to create tenant: {str(e)}")


async def get_tenant(
    session: AsyncSession,
    tenant_id: int
) -> Optional[Tenant]:
    """
    Get a single tenant by ID
    
    Args:
        session: Database session
        tenant_id: Tenant's ID
    
    Returns:
        Tenant object or None if not found
    """
    result = await session.execute(
        select(Tenant).where(Tenant.id == tenant_id)
    )
    return result.scalar_one_or_none()


async def get_tenant_by_name_exact(
    session: AsyncSession,
    name: str
) -> Optional[Tenant]:
    """
    Get tenant by exact name match
    
    Args:
        session: Database session
        name: Exact tenant name
    
    Returns:
        Tenant object or None
    """
    result = await session.execute(
        select(Tenant).where(Tenant.name == name)
    )
    return result.scalar_one_or_none()


async def get_all_tenants(
    session: AsyncSession,
    skip: int = 0,
    limit: int = 100,
    search: Optional[str] = None,
    active_only: bool = False
) -> List[Tenant]:
    """
    Get all tenants with optional filtering
    
    Args:
        session: Database session
        skip: Pagination offset
        limit: Maximum results
        search: Optional search term for tenant name
        active_only: If True, only return active tenants
    
    Returns:
        List of Tenant objects
    """
    query = select(Tenant)
    
    # Filter by active status
    if active_only:
        query = query.where(Tenant.is_active == True)
    
    # Search by name (case-insensitive)
    if search:
        query = query.where(Tenant.name.ilike(f"%{search}%"))
    
    # Order by name
    query = query.order_by(Tenant.name)
    
    # Pagination
    query = query.offset(skip).limit(limit)
    
    result = await session.execute(query)
    return result.scalars().all()


async def update_tenant(
    session: AsyncSession,
    tenant_id: int,
    tenant_data: TenantUpdate
) -> Tenant:
    """
    Update tenant details
    
    Allowed updates:
    - name (will NOT change schema name - too dangerous)
    - plan (free → pro → enterprise)
    - is_active (enable/disable tenant)
    
    Supports partial updates (PATCH pattern)
    Only provided fields will be updated
    
    Args:
        session: Database session
        tenant_id: Tenant ID to update
        tenant_data: TenantUpdate schema with fields to update
    
    Returns:
        Updated Tenant object
    
    Raises:
        ResourceNotFoundException: If tenant doesn't exist 
    """
    tenant = await get_tenant(session, tenant_id)
    
    if not tenant:
        raise ResourceNotFoundException("Tenant", tenant_id)
    
    # Get only the fields that were actually provided
    update_data = tenant_data.model_dump(exclude_unset=True)
    
    # Apply updates
    for field, value in update_data.items():
        setattr(tenant, field, value)
    
    await session.commit()
    await session.refresh(tenant)
    
    return tenant


async def delete_tenant(
    session: AsyncSession,
    tenant_id: int
) -> bool:
    """
    Delete a tenant and its schema
    
    Args:
        session: Database session
        tenant_id: Tenant ID to delete
    
    Returns:
        True if deleted successfully
    
    Raises:
        ResourceNotFoundException: If tenant doesn't exist
    """
    tenant = await get_tenant(session, tenant_id)
    
    if not tenant:
        raise ResourceNotFoundException("Tenant", tenant_id)
    
    schema_name = tenant.schema_name
    
    try:
        # Drop the schema (CASCADE removes all tables inside)
        await session.execute(text(f'DROP SCHEMA IF EXISTS "{schema_name}" CASCADE'))
        
        # Delete tenant record
        await session.execute(delete(Tenant).where(Tenant.id == tenant_id))
        
        await session.commit()
        return True
    
    except Exception as e:
        await session.rollback()
        raise Exception(f"Failed to delete tenant: {str(e)}")


async def activate_tenant(
    session: AsyncSession,
    tenant_id: int
) -> Tenant:
    """
    Activate a tenant (set is_active=True)
    
    Args:
        session: Database session
        tenant_id: Tenant ID to activate
    
    Returns:
        Updated Tenant object
    """
    tenant = await get_tenant(session, tenant_id)
    
    if not tenant:
        raise ResourceNotFoundException("Tenant", tenant_id)
    
    tenant.is_active = True
    
    await session.commit()
    await session.refresh(tenant)
    
    return tenant


async def deactivate_tenant(
    session: AsyncSession,
    tenant_id: int
) -> Tenant:
    """
    Deactivate a tenant (soft delete)
    
    Preferred over hard delete - preserves data
    
    Args:
        session: Database session
        tenant_id: Tenant ID to deactivate
    
    Returns:
        Updated Tenant object
    """
    tenant = await get_tenant(session, tenant_id)
    
    if not tenant:
        raise ResourceNotFoundException("Tenant", tenant_id)
    
    tenant.is_active = False
    
    await session.commit()
    await session.refresh(tenant)
    
    return tenant