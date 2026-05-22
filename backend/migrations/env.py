from logging.config import fileConfig
import sys
import os
from sqlalchemy import engine_from_config, text, pool

from dotenv import load_dotenv
load_dotenv()

sys.path.append(os.getcwd())

from alembic import context
from app.core.config import settings
from app.core.database import Base
from app.models.users import User
from app.models.tenants import Tenant
# DO NOT import business models (Supplier, Product, Inventory) here.
# Those tables live in tenant schemas and are managed separately.

import urllib.parse
password_encoded = urllib.parse.quote_plus(settings.DB_PASSWORD)
target_metadata = Base.metadata
# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
# from myapp import mymodel
# target_metadata = mymodel.Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.

def get_db_url() -> str:
    """
    Build the database URL for Alembic's SYNC connection.

    We use psycopg (sync) here, NOT asyncpg.
    The URL format is: postgresql+psycopg://user:pass@host:port/db

    Values come from environment variables (same .env your app uses).
    This means you never hard-code credentials anywhere.
    """
    
    return (
        f"postgresql+psycopg://{settings.DB_USER}:{password_encoded}@"
        f"{settings.DB_HOST}:{settings.DB_PORT}/{settings.DB_NAME}"
    )

def include_object(object, name, type_, reflected, compare_to):
    """
    Filter which DB objects Alembic should manage.

    PURPOSE: Prevent Alembic from trying to migrate tenant schema tables.

    HOW IT WORKS:
    When autogenerate scans the DB it finds ALL tables across ALL schemas.
    Without this filter it would:
    - Try to drop tenant_acme.suppliers (it's not in our metadata)
    - Create duplicate migrations every time

    This filter tells Alembic:
    - Manage tables in the "public" schema
    - Ignore everything in tenant_* schemas
    - Ignore SQLAlchemy internal tables (spatial_ref_sys, etc.)
    """
    if type_ == "table":
        # Only manage tables explicitly in the public schema
        schema = getattr(object, "schema", None)
        if schema is not None and schema != "public":
            return False
        
        table_key = name if not schema else f"{schema}.{name}"
        
        if table_key not in target_metadata.tables:
            return False
    return True

def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url=get_db_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_schemas=True,
        include_object=include_object,
        # Ensure all DDL runs in the public schema
        version_table_schema="public",
    )

    with context.begin_transaction():
        context.execute(text("SET search_path TO public"))
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    
    
    connectable = engine_from_config(
        {"sqlalchemy.url": get_db_url()}, 
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
        
    with connectable.connect() as connection:
        context.configure(
            connection=connection, 
            target_metadata=target_metadata, 
            include_object=include_object,
            include_schemas=True,
            version_table_schema="public",
            render_as_batch=False,
            compare_type=True,
            compare_server_default=True
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
