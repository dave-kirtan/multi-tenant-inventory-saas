from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
)
from app.core.config import settings
from sqlalchemy.orm import declarative_base
import urllib.parse
from sqlalchemy import event, text

Base=declarative_base()

# Encode password safely
password_encoded = urllib.parse.quote_plus(settings.DB_PASSWORD)

class AsyncDatabaseSession:
    """Asynchronous database session to store real time input-output query with database."""
    def __init__(self):
        self._engine = None
        self._session_factory: async_sessionmaker[AsyncSession] | None = None

    def init(self) -> None:
        DATABASE_URL = (
            f"postgresql+asyncpg://{settings.DB_USER}:"
            f"{password_encoded}@"
            f"{settings.DB_HOST}:{settings.DB_PORT}/"
            f"{settings.DB_NAME}"
        )

        self._engine = create_async_engine(
            DATABASE_URL,
            echo=False,
            future=True,
            pool_recycle=3600,
        )

        self._session_factory = async_sessionmaker(
            bind=self._engine,
            expire_on_commit=False,
            autoflush=False,
            class_=AsyncSession,
        )

    async def create_all(self) -> None:
        """Create all tables"""
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def session(self) -> AsyncGenerator[AsyncSession, None]:
        """FastAPI dependency."""
        async with self._session_factory() as session:
            try:
                yield session
            finally:
                await session.close()

    async def get_tenant_session(self, tenant_schema: str) -> AsyncGenerator[AsyncSession, None]:
        """
        Creates a session scoped to a specific PostgreSQL schema.

        Uses an ``after_begin`` event listener so that *every* transaction
        executed by this session (including the implicit new transaction
        that SQLAlchemy starts after each ``commit()``) automatically runs
        ``SET search_path TO <tenant_schema>``.

        This solves the problem where ``session.commit()`` releases the
        pooled connection, and the next query checks out a different
        connection whose ``search_path`` is still ``public``.
        """
        async with self._session_factory() as session:
            # ── Register a synchronous event that fires at the start of
            #    every transaction on this specific session instance. ──
            @event.listens_for(session.sync_session, "after_begin")
            def _set_search_path(sync_session, transaction, connection):
                connection.execute(text(f"SET search_path TO {tenant_schema}"))

            try:
                # Eagerly start the first transaction so the listener fires
                # immediately and the very first query uses the tenant schema.
                await session.connection()
                yield session
            finally:
                await session.close()

db = AsyncDatabaseSession()
db.init()