"""
Task-Safe Database Sessions for Celery Workers  (synchronous edition)

WHY SYNCHRONOUS?
──────────────────────────────────────────────────────────────────────────
The Celery worker uses the gevent pool with monkey.patch_all(), which
conflicts with asyncio.run() + asyncpg.  asyncpg relies on a native
asyncio event loop, but gevent's monkey patching interferes with the
loop internals, causing tasks to hang or deadlock.

SOLUTION:
Use plain psycopg2 (synchronous) connections inside Celery tasks.
Celery tasks are inherently synchronous — there is no benefit to using
async I/O inside them.  Each task gets a fresh connection, executes its
SQL, and closes the connection.  Simple, reliable, no gevent conflicts.
"""

import os
from contextlib import contextmanager

import psycopg2
import psycopg2.extras
from dotenv import load_dotenv

load_dotenv()


def _build_dsn() -> str:
    """Build a psycopg2 connection string from the same env vars as FastAPI."""
    return (
        f"host={os.environ['DB_HOST']} "
        f"port={os.environ.get('DB_PORT', '5432')} "
        f"dbname={os.environ['DB_NAME']} "
        f"user={os.environ['DB_USER']} "
        f"password={os.environ['DB_PASSWORD']}"
    )


@contextmanager
def task_session():
    """
    Synchronous context manager — yields a psycopg2 connection for the
    PUBLIC schema.

    Usage inside a Celery task::

        with task_session() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT ...")
                rows = cur.fetchall()
    """
    conn = psycopg2.connect(_build_dsn())
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def task_tenant_session(schema: str):
    """
    Synchronous context manager — yields a psycopg2 connection scoped
    to a tenant schema via SET search_path.

    Usage inside a Celery task::

        with task_tenant_session("tenant_acme") as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT * FROM suppliers")
                rows = cur.fetchall()
    """
    conn = psycopg2.connect(_build_dsn())
    try:
        with conn.cursor() as cur:
            cur.execute(f'SET search_path TO "{schema}"')
        conn.commit()
        yield conn
    finally:
        conn.close()