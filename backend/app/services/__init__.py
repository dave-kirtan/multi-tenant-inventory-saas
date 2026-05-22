"""
CRUD Package - Data Access Layer

All database operations go through these CRUD functions.
They handle:
- Business logic
- Data validation
- Error handling
- Multi-tenancy enforcement
"""

# Tenant operations (super admin only)
from app.services.tenant_service import (
    create_tenant,
    get_tenant,
    get_tenant_by_name_exact,
    get_all_tenants,
    update_tenant,
    delete_tenant,
    create_tenant_schema,
    create_tenant_tables
)

# User operations
from app.services.user_service import (
    create_user,
    authenticate_user,
    get_user,
    get_user_by_email,
    get_users_by_tenant,
    get_all_users,
    update_user,
    delete_user,
    change_user_role,
    deactivate_user,
    reactivate_user,
    change_user_password,
    get_user_count_by_tenant,
)

# Supplier operations (tenant-scoped)
from app.services.supplier_service import (
    create_supplier,
    get_supplier,
    get_suppliers,
    get_supplier_count,
    update_supplier,
    delete_supplier,
    activate_supplier,
    deactivate_supplier
)

# Product operations (tenant-scoped)
from app.services.product_service import (
    create_product,
    get_product,
    get_product_by_sku,
    get_products,
    get_products_by_supplier,
    get_product_count,
    get_categories,
    update_product,
    delete_product,
    update_product_price
)

# Inventory operations (tenant-scoped)
from app.services.inventory_service import (
    create_inventory,
    get_inventory,
    get_inventory_by_product,
    get_all_inventory,
    get_low_stock_items,
    update_inventory,
    adjust_inventory_quantity,
    reserve_inventory,
    unreserve_inventory,
    delete_inventory,
    get_total_inventory_value,
    get_inventory_summary
)

__all__ = [
    # Tenants
    "create_tenant",
    "get_tenant",
    "get_tenant_by_name_exact",
    "get_all_tenants",
    "update_tenant",
    "delete_tenant",
    "create_tenant_schema",
    "create_tenant_tables",
    # Users
    "create_user",
    "authenticate_user",
    "get_user",
    "get_user_by_email",
    "get_users_by_tenant",
    "get_all_users",
    "update_user",
    "delete_user",
    "change_user_role",
    "deactivate_user",
    "reactivate_user",
    "change_user_password",
    "get_user_count_by_tenant",
    # Suppliers
    "create_supplier",
    "get_supplier",
    "get_suppliers",
    "get_supplier_count",
    "update_supplier",
    "delete_supplier",
    "activate_supplier",
    "deactivate_supplier",
    # Products
    "create_product",
    "get_product",
    "get_product_by_sku",
    "get_products",
    "get_products_by_supplier",
    "get_product_count",
    "get_categories",
    "update_product",
    "delete_product",
    "update_product_price",
    # Inventory
    "create_inventory",
    "get_inventory",
    "get_inventory_by_product",
    "get_all_inventory",
    "get_low_stock_items",
    "update_inventory",
    "adjust_inventory_quantity",
    "reserve_inventory",
    "unreserve_inventory",
    "delete_inventory",
    "get_total_inventory_value",
    "get_inventory_summary",
]