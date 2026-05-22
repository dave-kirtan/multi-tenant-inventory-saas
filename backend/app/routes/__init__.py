"""
API Routes Package

All API endpoints organized by resource
"""

from app.routes import auth, tenants, suppliers, products, inventory, users, tasks

__all__ = [
    "auth",
    "tenants",
    "users",
    "tasks",
    "suppliers",
    "products",
    "inventory",
]