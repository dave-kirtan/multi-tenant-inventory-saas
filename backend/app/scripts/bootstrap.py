"""
Bootstrap Script - One-time Setup for data seeding

This is a one-time operation. Never run this twice.

Usage:
    python -m app.scripts.bootstrap
"""

import asyncio
import logging
import re
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from sqlalchemy.future import select
import os
from dotenv import load_dotenv

from app.core.database import db
from app.core.auth import hash_password
from app.models.tenants import Tenant
from app.models.users import User, UserRole

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)s  %(message)s"
)
logger = logging.getLogger(__name__)

load_dotenv()

PLATFORM_TENANT_NAME  = os.getenv("PLATFORM_TENANT_NAME")
SUPER_ADMIN_EMAIL     = os.getenv("SUPER_ADMIN_EMAIL")
SUPER_ADMIN_PASSWORD  = os.getenv("SUPER_ADMIN_PASSWORD")
SUPER_ADMIN_FULLNAME  = os.getenv("SUPER_ADMIN_FULLNAME")

def _sanitize_schema_name(name: str) -> str:
    clean = re.sub(r'[^a-zA-Z0-9\s]', '', name)
    clean = clean.replace(' ', '_').lower()
    return f"tenant_{clean}"[:63]

async def _schema_exists(session: AsyncSession, schema_name: str) -> bool:
    result = await session.execute(
        text("SELECT 1 FROM information_schema.schemata WHERE schema_name = :s"),
        {"s": schema_name}
    )
    return result.scalar_one_or_none() is not None

async def _user_exists(session: AsyncSession, email: str) -> bool:
    result = await session.execute(
        select(User).where(User.email == email)
    )
    return result.scalar_one_or_none() is not None

async def _tenant_exists(session: AsyncSession, name: str) -> bool:
    result = await session.execute(
        select(Tenant).where(Tenant.name == name)
    )
    return result.scalar_one_or_none() is not None


async def bootstrap():
    logger.info("=" * 55)
    logger.info("  BOOTSTRAP: Creating platform tenant & super admin")
    logger.info("=" * 55)

    # 1. Make sure public-schema tables exist first
    logger.info("Step 1/4 → Ensuring database tables exist …")
    await db.create_all()

    async for session in db.session():

        # ── Guard: don't run twice ────────────────────────────
        if await _user_exists(session, SUPER_ADMIN_EMAIL):
            logger.warning("Super admin already exists – bootstrap skipped.")
            logger.info(f"  Email : {SUPER_ADMIN_EMAIL}")
            logger.info("  If you forgot the password, update it manually.")
            return

        # ── Step 2: Create the platform tenant ───────────────
        logger.info("Step 2/4 → Creating platform tenant …")

        if await _tenant_exists(session, PLATFORM_TENANT_NAME):
            # Reuse existing tenant
            result = await session.execute(
                select(Tenant).where(Tenant.name == PLATFORM_TENANT_NAME)
            )
            tenant = result.scalar_one()
            logger.info(f"  Tenant already exists → id={tenant.id}")
        else:
            schema_name = _sanitize_schema_name(PLATFORM_TENANT_NAME)

            tenant = Tenant(
                name=PLATFORM_TENANT_NAME,
                schema_name=schema_name,
                plan="enterprise",
                is_active=True
            )
            session.add(tenant)
            await session.flush()          # gives us tenant.id

            # Create the physical schema (platform admin doesn't need
            # supplier/product tables, but keep it consistent)
            if not await _schema_exists(session, schema_name):
                await session.execute(
                    text(f'CREATE SCHEMA IF NOT EXISTS "{schema_name}"')
                )

            await session.commit()
            await session.refresh(tenant)
            logger.info(f"  ✅ Tenant created  → id={tenant.id}  schema={schema_name}")

        # ── Step 3: Create the super admin user ──────────────
        logger.info("Step 3/4 → Creating super admin user …")

        hashed_pw = hash_password(SUPER_ADMIN_PASSWORD)

        super_admin = User(
            email=SUPER_ADMIN_EMAIL,
            password_hash=hashed_pw,
            full_name=SUPER_ADMIN_FULLNAME,
            role=UserRole.SUPER_ADMIN,
            tenant_id=tenant.id,
            is_active=True
        )
        session.add(super_admin)
        await session.commit()
        await session.refresh(super_admin)

        logger.info(f"  ✅ Super admin created → id={super_admin.id}")

        # ── Step 4: Print summary ─────────────────────────────
        logger.info("Step 4/4 → Done!")
        logger.info("")
        logger.info("=" * 55)
        logger.info("  BOOTSTRAP COMPLETE")
        logger.info("=" * 55)
        logger.info(f"  Tenant      : {PLATFORM_TENANT_NAME} (id={tenant.id})")
        logger.info(f"  Email       : {SUPER_ADMIN_EMAIL}")
        logger.info(f"  Password    : {SUPER_ADMIN_PASSWORD}")
        logger.info("  Role         :  SUPER_ADMIN")
        logger.info("")
        logger.info("  Next steps:")
        logger.info("  1. Start server → uvicorn app.main:app --reload")
        logger.info("  2. Login        → POST /api/auth/login")
        logger.info("  3. Create tenant→ POST /api/tenants  (use token above)")
        logger.info("  4. Register users for each new tenant")
        logger.info("=" * 55)


if __name__ == "__main__":
    asyncio.run(bootstrap())