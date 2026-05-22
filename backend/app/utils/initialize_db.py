"""
Database Initialization Script

Creates the public schema tables (users, tenants)

Run this once before starting the application:
    python -m app.scripts.init_db
"""

import asyncio
import logging
from app.core.database import db, Base
from app.core.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def init_database():
    """
    Initialize database tables in public schema
    
    Creates:
    - public.tenants
    - public.users
    
    NOTE: Tenant-specific schemas (tenant_xxx) are created
    dynamically when tenants are created via the API
    """
    logger.info(f"Initializing database: {settings.DB_NAME}")
    logger.info(f"Host: {settings.DB_HOST}:{settings.DB_PORT}")
    
    try:
        # Create all tables defined in models
        await db.create_all()
        
        logger.info("Database tables created successfully!")
        logger.info("Tables created:")
        logger.info("   - public.tenants")
        logger.info("   - public.users")
        logger.info("")
        logger.info("Next steps:")
        logger.info("   1. Start the application: uvicorn app.main:app --reload")
        logger.info("   2. Create a tenant: POST /api/tenants")
        logger.info("   3. Register users: POST /api/auth/register")
        logger.info("   4. Login: POST /api/auth/login")
        logger.info("")
        logger.info("API Documentation: http://localhost:8000/docs")
        
    except Exception as e:
        logger.error(f"Error initializing database: {str(e)}")
        raise


if __name__ == "__main__":
    asyncio.run(init_database())