"""
Multi-Tenant SaaS Backend for Supply Chain Management
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging
from textwrap import dedent

from app.core.config import settings
from app.core.database import db
from app.core.limiter import limiter
from app.core.middleware import (
    LoggingMiddleware,
    SecurityHeadersMiddleware,
    RequestSizeLimitMiddleware,
)
from app.core.exception_helper import init_exception_handlers
from contextlib import asynccontextmanager

# Import routers
from app.routes import auth, tenants, suppliers, products, inventory, users, tasks

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Lifespan 

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan — runs once on startup, once on shutdown.

    STARTUP RESPONSIBILITIES (read-only):
    1. Verify the database is reachable
    2. Verify migrations are up to date — warn loudly if not
    3. Log environment context for operators
    """
    logger.info(f"Starting {settings.APP_NAME}  [{settings.ENV_STATE}]")

    # 1. Connectivity check 
    try:
        from sqlalchemy import text
        async with db._engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        logger.info("✅ Database connectivity verified")
    except Exception as exc:
        logger.error(
            f"❌ Database connectivity check FAILED: {exc}\n"
            "   The app will start but all DB-dependent routes will fail.\n"
            "   Check DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD in .env"
        )

    # 2. Migration state check 
    # Compare the revision currently in the database (alembic_version table)
    # against the head revision compiled into the codebase.
    try:
        from sqlalchemy import text
        from alembic.config import Config
        from alembic.runtime.migration import MigrationContext
        from alembic.script import ScriptDirectory

        alembic_cfg = Config("alembic.ini")
        script = ScriptDirectory.from_config(alembic_cfg)
        head_revision = script.get_current_head()

        async with db._engine.connect() as conn:
            # MigrationContext needs a sync connection — use run_sync
            def _get_current(sync_conn):
                ctx = MigrationContext.configure(sync_conn)
                return ctx.get_current_revision()

            current_revision = await conn.run_sync(_get_current)

        if current_revision == head_revision:
            logger.info(f"✅ Migrations up to date (head: {head_revision})")
        elif current_revision is None:
            logger.warning(
                "⚠️  No migrations have been applied to this database.\n"
                "   Run: alembic upgrade head\n"
                "   Then: python -m app.scripts.bootstrap"
            )
        else:
            logger.warning(
                f"⚠️  Database is behind the codebase.\n"
                f"   Current : {current_revision}\n"
                f"   Head    : {head_revision}\n"
                f"   Run     : alembic upgrade head"
            )

    except FileNotFoundError:
        # alembic.ini not found — likely running tests or a non-standard layout
        logger.debug("alembic.ini not found — skipping migration state check")
    except Exception as exc:
        # Don't crash startup just because the version check failed
        logger.warning(f"⚠️  Could not verify migration state: {exc}")

    # 3. Environment context 
    if settings.ENV_STATE == "development":
        logger.info("Docs → http://localhost:8000/docs")
        logger.info("ReDoc → http://localhost:8000/redoc")

    yield

    # Shutdown 
    logger.info(f"Shutting down {settings.APP_NAME}")

# Create FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    description=dedent("""
    ## Multi-Tenant SaaS Backend
    
    Supply Chain Management System with secure tenant isolation.
    
    ### Features:
    - **JWT Authentication** - Secure token-based auth
    - **Multi-Tenancy** - Complete data isolation per organization
    - **RBAC** - Role-based access control (Viewer, Manager, Admin, Super Admin)
    - **Inventory Management** - Track stock levels, suppliers, products
    - **Reporting** - Inventory value, low stock alerts
    
    ### Authentication:
    1. Register: `POST /auth/register`
    2. Login: `POST /auth/login` (get JWT token)
    3. Use token: Add header `Authorization: Bearer <your_token>`
    
    ### Multi-Tenancy:
    Each tenant has isolated data in separate PostgreSQL schemas.
    Users can only access data from their own tenant.
    """),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)
app.state.limiter = limiter

_cors_origins = (
    ["*"]
    if settings.ENV_STATE == "development"
    else getattr(settings, "ALLOWED_ORIGINS", ["*"])
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)


# Custom logging and header middleware
app.add_middleware(LoggingMiddleware)

app.add_middleware(
    SecurityHeadersMiddleware,
    is_production=(settings.ENV_STATE == "production"),
)

app.add_middleware(
    RequestSizeLimitMiddleware,
    max_body_size=1 * 1024 * 1024,  # 1 MB
)

# Register global exception handlers
init_exception_handlers(app)

# ROUTES 
# Health check
@app.get("/", tags=["Health"])
async def root():
    """
    Root endpoint - Health check
    
    Returns application status and version
    """
    return {
        "app": settings.APP_NAME,
        "status": "online",
        "version": "1.0.0",
        "environment": settings.ENV_STATE,
        "docs": "/docs",
        "message": "Welcome to the Multi-Tenant SaaS API"
    }

@app.get("/health", tags=["Health"])
async def health_check():
    """
    Detailed health check
    
    Can be extended to check database connectivity, etc.
    """
    return {
        "status": "healthy",
        "database": "connected",
        "environment": settings.ENV_STATE
    }

# Include API routers
app.include_router(auth.router, prefix="/api")
app.include_router(tenants.router, prefix="/api")
app.include_router(users.router, prefix="/api")
app.include_router(suppliers.router, prefix="/api")
app.include_router(products.router, prefix="/api")
app.include_router(inventory.router, prefix="/api")
app.include_router(tasks.router, prefix="/api")