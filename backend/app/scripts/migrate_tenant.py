"""
Tenant Schema Migration Script

PURPOSE:
Alembic manages public.tenants and public.users.
This script manages the BUSINESS tables inside each tenant schema:
  - {schema}.suppliers
  - {schema}.products
  - {schema}.inventory

WHY NOT ALEMBIC FOR TENANT SCHEMAS?
Alembic works by maintaining a single `alembic_version` table.
With N tenants you'd need N version tables and N simultaneous migrations.
This script takes a simpler, explicit approach that scales naturally.

WHEN TO RUN:
1. When a NEW tenant is created (called by crud/tenants.py)
2. When you add a column to a tenant table (run manually via CLI)
3. In CI/CD before deployment to migrate all existing tenants

USAGE:
  # Migrate a specific tenant schema
  python -m app.scripts.migrate_tenant tenant_acme_corporation

  # Migrate ALL tenant schemas (deployment command)
  python -m app.scripts.migrate_tenant --all

  # Show current schema version for all tenants
  python -m app.scripts.migrate_tenant --status

HOW VERSIONING WORKS:
Each tenant schema has a `schema_migrations` table:
  id        - migration identifier (e.g., "0001_initial")
  applied_at - when it was applied

When you run this script, it checks which migrations have NOT been
applied and runs them in order. Idempotent — safe to run multiple times.
"""

import asyncio
import argparse
import logging
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from app.core.database import db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
)
logger = logging.getLogger(__name__)


# ── Migration definitions ─────────────────────────────────────────────────────
# Add new migrations here in order. Each is a tuple of:
#   (migration_id, upgrade_sql_template, downgrade_sql_template)
#
# Use {schema} as a placeholder — it's replaced with the real schema name.
# The migration_id must be unique and should be sortable (prefixed numbers).

TENANT_MIGRATIONS: list[tuple[str, str, str]] = [
    (
        "0001_initial_tenant_tables",
        # ── UPGRADE ──────────────────────────────────────────────────────────
        """
        CREATE TABLE IF NOT EXISTS "{schema}".suppliers (
            id               SERIAL PRIMARY KEY,
            name             VARCHAR(200) NOT NULL,
            contact_person   VARCHAR(100),
            email            VARCHAR(255),
            phone            VARCHAR(20),
            address          TEXT,
            tax_id           VARCHAR(50),
            payment_terms    VARCHAR(100),
            is_active        BOOLEAN DEFAULT TRUE,
            created_at       TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at       TIMESTAMP WITH TIME ZONE
        );

        CREATE TABLE IF NOT EXISTS "{schema}".products (
            id               SERIAL PRIMARY KEY,
            sku              VARCHAR(50) UNIQUE NOT NULL,
            name             VARCHAR(200) NOT NULL,
            description      TEXT,
            category         VARCHAR(100),
            unit_price       FLOAT NOT NULL,
            currency         VARCHAR(3) DEFAULT 'USD',
            weight           FLOAT,
            dimensions       VARCHAR(50),
            supplier_id      INTEGER NOT NULL
                             REFERENCES "{schema}".suppliers(id) ON DELETE CASCADE,
            created_at       TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at       TIMESTAMP WITH TIME ZONE
        );

        CREATE TABLE IF NOT EXISTS "{schema}".inventory (
            id                  SERIAL PRIMARY KEY,
            product_id          INTEGER NOT NULL
                                REFERENCES "{schema}".products(id) ON DELETE CASCADE,
            quantity            INTEGER NOT NULL DEFAULT 0,
            reserved_quantity   INTEGER DEFAULT 0,
            warehouse_location  VARCHAR(100) DEFAULT 'Main Warehouse',
            min_stock_level     INTEGER DEFAULT 10,
            max_stock_level     INTEGER DEFAULT 1000,
            reorder_point       INTEGER DEFAULT 20,
            last_restocked_at   TIMESTAMP WITH TIME ZONE,
            created_at          TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at          TIMESTAMP WITH TIME ZONE
        );

        CREATE INDEX IF NOT EXISTS idx_{schema_safe}_suppliers_name
            ON "{schema}".suppliers(name);
        CREATE INDEX IF NOT EXISTS idx_{schema_safe}_products_sku
            ON "{schema}".products(sku);
        CREATE INDEX IF NOT EXISTS idx_{schema_safe}_products_supplier
            ON "{schema}".products(supplier_id);
        CREATE INDEX IF NOT EXISTS idx_{schema_safe}_inventory_product
            ON "{schema}".inventory(product_id);
        """,
        # ── DOWNGRADE ─────────────────────────────────────────────────────────
        """
        DROP TABLE IF EXISTS "{schema}".inventory   CASCADE;
        DROP TABLE IF EXISTS "{schema}".products    CASCADE;
        DROP TABLE IF EXISTS "{schema}".suppliers   CASCADE;
        """,
    ),

    (
        "0002_add_product_barcode",
        '''
        ALTER TABLE "{schema}".products
            ADD COLUMN IF NOT EXISTS barcode VARCHAR(50);

        CREATE INDEX IF NOT EXISTS idx_{schema_safe}_products_barcode
            ON "{schema}".products(barcode);
        ''',
        '''
        DROP INDEX IF EXISTS idx_{schema_safe}_products_barcode;
        ALTER TABLE "{schema}".products DROP COLUMN IF EXISTS barcode;
        ''',
    ),
]


# ── Core migration engine ─────────────────────────────────────────────────────

async def _ensure_migrations_table(session: AsyncSession, schema: str) -> None:
    """Create the schema_migrations tracking table if it doesn't exist."""
    await session.execute(text(f"""
        CREATE TABLE IF NOT EXISTS "{schema}".schema_migrations (
            id          VARCHAR(100) PRIMARY KEY,
            applied_at  TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        )
    """))
    await session.commit()


async def _get_applied_migrations(session: AsyncSession, schema: str) -> set[str]:
    """Return the set of migration IDs already applied to this schema."""
    result = await session.execute(
        text(f'SELECT id FROM "{schema}".schema_migrations ORDER BY id')
    )
    return {row[0] for row in result.fetchall()}


async def _record_migration(session: AsyncSession, schema: str, migration_id: str) -> None:
    """Mark a migration as applied."""
    await session.execute(
        text(f'INSERT INTO "{schema}".schema_migrations (id) VALUES (:id)'),
        {"id": migration_id},
    )
    await session.commit()


async def _remove_migration_record(session: AsyncSession, schema: str, migration_id: str) -> None:
    """Remove a migration record (for downgrade)."""
    await session.execute(
        text(f'DELETE FROM "{schema}".schema_migrations WHERE id = :id'),
        {"id": migration_id},
    )
    await session.commit()


async def migrate_schema(session: AsyncSession, schema: str) -> int:
    """
    Apply all pending migrations to a single tenant schema.

    Args:
        session: Database session (should be a public-schema session)
        schema:  The tenant schema name (e.g., "tenant_acme_corporation")

    Returns:
        Number of migrations applied (0 means already up to date)
    """
    # Ensure the schema exists
    result = await session.execute(
        text("SELECT 1 FROM information_schema.schemata WHERE schema_name = :s"),
        {"s": schema},
    )
    if not result.scalar_one_or_none():
        raise ValueError(f"Schema '{schema}' does not exist. Create the tenant first.")

    await _ensure_migrations_table(session, schema)
    applied = await _get_applied_migrations(session, schema)

    # schema_safe is used in index names — must be a valid identifier
    schema_safe = schema.replace("-", "_")

    count = 0
    for migration_id, upgrade_sql, _downgrade_sql in TENANT_MIGRATIONS:
        if migration_id in applied:
            logger.debug(f"  [{schema}] SKIP  {migration_id} (already applied)")
            continue

        logger.info(f"  [{schema}] APPLY {migration_id}")

        # Replace placeholders in the SQL template
        sql = upgrade_sql.format(schema=schema, schema_safe=schema_safe)

        # Execute each statement individually (psql-style splitting)
        for statement in [s.strip() for s in sql.split(";") if s.strip()]:
            await session.execute(text(statement))

        await session.commit()
        await _record_migration(session, schema, migration_id)
        count += 1

    return count


async def downgrade_schema(session: AsyncSession, schema: str, steps: int = 1) -> int:
    """
    Reverse the last N migrations from a tenant schema.

    Args:
        session: Database session
        schema:  Tenant schema name
        steps:   How many migrations to reverse (default: 1)

    Returns:
        Number of migrations reversed
    """
    await _ensure_migrations_table(session, schema)
    applied = await _get_applied_migrations(session, schema)

    # Get applied migrations in reverse order
    applied_in_order = [
        (mid, up, down)
        for (mid, up, down) in TENANT_MIGRATIONS
        if mid in applied
    ]
    to_reverse = list(reversed(applied_in_order))[:steps]
    schema_safe = schema.replace("-", "_")

    count = 0
    for migration_id, _upgrade_sql, downgrade_sql in to_reverse:
        logger.info(f"  [{schema}] REVERT {migration_id}")
        sql = downgrade_sql.format(schema=schema, schema_safe=schema_safe)

        for statement in [s.strip() for s in sql.split(";") if s.strip()]:
            await session.execute(text(statement))

        await session.commit()
        await _remove_migration_record(session, schema, migration_id)
        count += 1

    return count


async def get_all_tenant_schemas(session: AsyncSession) -> list[str]:
    """Return all tenant schema names from the public.tenants table."""
    result = await session.execute(
        text("SELECT schema_name FROM public.tenants WHERE is_active = TRUE ORDER BY schema_name")
    )
    return [row[0] for row in result.fetchall()]


async def get_schema_status(session: AsyncSession, schema: str) -> dict:
    """Return migration status for a schema."""
    try:
        await _ensure_migrations_table(session, schema)
        applied = await _get_applied_migrations(session, schema)
        all_ids = {mid for mid, _, _ in TENANT_MIGRATIONS}
        pending = all_ids - applied
        return {
            "schema": schema,
            "applied": sorted(applied),
            "pending": sorted(pending),
            "up_to_date": len(pending) == 0,
        }
    except Exception as e:
        return {"schema": schema, "error": str(e)}


# ── CLI entry point ───────────────────────────────────────────────────────────

async def main():
    parser = argparse.ArgumentParser(
        description="Migrate tenant schema(s)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Migrate one tenant
  python -m app.scripts.migrate_tenant tenant_acme_corporation

  # Migrate all tenants (use in deployment pipeline)
  python -m app.scripts.migrate_tenant --all

  # Check status without applying
  python -m app.scripts.migrate_tenant --status

  # Downgrade last migration for one tenant
  python -m app.scripts.migrate_tenant tenant_acme_corporation --downgrade 1
        """,
    )
    parser.add_argument("schema", nargs="?", help="Tenant schema name (e.g., tenant_acme)")
    parser.add_argument("--all",       action="store_true", help="Migrate all active tenant schemas")
    parser.add_argument("--status",    action="store_true", help="Show migration status, don't apply")
    parser.add_argument("--downgrade", type=int, metavar="N", help="Reverse last N migrations")

    args = parser.parse_args()

    if not args.schema and not args.all and not args.status:
        parser.error("Provide a schema name, --all, or --status")

    async for session in db.session():
        if args.status:
            # Show status for all tenants
            schemas = await get_all_tenant_schemas(session)
            if not schemas:
                logger.info("No active tenants found.")
                return
            for schema in schemas:
                status = await get_schema_status(session, schema)
                icon = "✅" if status.get("up_to_date") else "⚠️ "
                print(f"{icon}  {schema}")
                if status.get("applied"):
                    print(f"     Applied : {', '.join(status['applied'])}")
                if status.get("pending"):
                    print(f"     Pending : {', '.join(status['pending'])}")
                if status.get("error"):
                    print(f"     Error   : {status['error']}")
            return

        schemas = (
            await get_all_tenant_schemas(session) if args.all
            else [args.schema]
        )

        total = 0
        for schema in schemas:
            logger.info(f"Processing schema: {schema}")
            try:
                if args.downgrade:
                    n = await downgrade_schema(session, schema, steps=args.downgrade)
                    logger.info(f"Reversed {n} migration(s)")
                else:
                    n = await migrate_schema(session, schema)
                    if n == 0:
                        logger.info("Already up to date")
                    else:
                        logger.info(f"Applied {n} migration(s)")
                total += n
            except Exception as e:
                logger.error(f"  ❌ Failed: {e}")

        logger.info(f"Done. Total changes: {total}")


if __name__ == "__main__":
    asyncio.run(main())