"""
Bulk Import Background Tasks

TASKS IN THIS MODULE:
1. bulk_import_products — import a list of products in batches, with progress
"""

import logging
from typing import Any

import psycopg2
import psycopg2.extras
from celery.utils.log import get_task_logger

from app.core.celery_app import celery_app
from app.core.celery_db import task_tenant_session

logger = get_task_logger(__name__)

CHUNK_SIZE = 100   # products per database transaction


@celery_app.task(
    name="app.tasks.imports.bulk_import_products",
    bind=True,
    max_retries=0,        # Do NOT auto-retry bulk imports — partial state is dangerous
    soft_time_limit=1800, # Warn after 30 minutes
    time_limit=3600,      # Hard kill after 60 minutes
)
def bulk_import_products(
    self,
    tenant_schema: str,
    tenant_name: str,
    products: list[dict[str, Any]],
) -> dict:
    """
    Import a list of products into a tenant schema in chunks.

    Each product dict must contain:
        sku         (str, required, unique)
        name        (str, required)
        unit_price  (float, required)
        supplier_id (int, required — must exist in this tenant's schema)

    Optional fields:
        description, category, currency, weight, dimensions

    UPSERT LOGIC:
    Uses INSERT ... ON CONFLICT (sku) DO UPDATE
    So re-importing the same file is safe — existing products are updated,
    new products are inserted.

    PROGRESS UPDATES:
    After each chunk the task state is updated to PROGRESS with a count.
    Clients polling GET /api/tasks/{job_id}/status see live progress.

    Args:
        tenant_schema: e.g. "tenant_acme_corporation"
        tenant_name:   Human-readable name for logging
        products:      List of product dicts (plain JSON-serialisable)

    Returns:
        {
            "total": N,
            "imported": N,
            "updated": N,
            "failed": N,
            "errors": [{ "row": N, "sku": "...", "error": "..." }, ...]
        }
    """
    total = len(products)
    logger.info(f"[{tenant_schema}] Bulk import started — {total} products")

    imported = 0
    updated = 0
    failed = 0
    errors = []

    # Split into chunks
    chunks = [products[i:i + CHUNK_SIZE] for i in range(0, total, CHUNK_SIZE)]
    total_chunks = len(chunks)

    for chunk_idx, chunk in enumerate(chunks):
        # Update task progress state
        self.update_state(
            state="PROGRESS",
            meta={
                "current": imported + updated + failed,
                "total": total,
                "chunk": chunk_idx + 1,
                "total_chunks": total_chunks,
                "imported": imported,
                "updated": updated,
                "failed": failed,
            },
        )

        chunk_imported, chunk_updated, chunk_errors = _import_chunk(
            tenant_schema, chunk, chunk_idx
        )
        imported += chunk_imported
        updated += chunk_updated
        failed += len(chunk_errors)
        errors.extend(chunk_errors)

        logger.info(
            f"[{tenant_schema}] Chunk {chunk_idx + 1}/{total_chunks} done — "
            f"+{chunk_imported} new, ~{chunk_updated} updated, "
            f"{len(chunk_errors)} failed"
        )

    result = {
        "tenant": tenant_name,
        "tenant_schema": tenant_schema,
        "total": total,
        "imported": imported,
        "updated": updated,
        "failed": failed,
        "errors": errors[:50],  # cap error list to avoid bloating Redis
        "truncated_errors": len(errors) > 50,
    }

    logger.info(
        f"[{tenant_schema}] Bulk import complete — "
        f"{imported} imported, {updated} updated, {failed} failed"
    )
    return result


def _import_chunk(
    schema: str,
    chunk: list[dict],
    chunk_idx: int,
) -> tuple[int, int, list[dict]]:
    """
    Import one chunk of products in a single transaction.

    If ANY row in the chunk causes an unexpected error (not a data
    error), the whole chunk is rolled back. The chunk-level rollback
    contains the damage — other chunks are unaffected.

    Returns:
        (imported_count, updated_count, errors)
    """
    chunk_imported = 0
    chunk_updated = 0
    chunk_errors = []

    with task_tenant_session(schema) as conn:
        with conn.cursor() as cur:
            for row_idx, product in enumerate(chunk):
                global_row = chunk_idx * CHUNK_SIZE + row_idx + 1
                sku = product.get("sku", f"ROW_{global_row}")

                # Validate required fields before touching the DB
                validation_error = _validate_product_row(product, global_row)
                if validation_error:
                    chunk_errors.append(validation_error)
                    continue

                try:
                    cur.execute("""
                        INSERT INTO products (
                            sku, name, description, category,
                            unit_price, currency, weight, dimensions,
                            supplier_id, created_at
                        ) VALUES (
                            %(sku)s, %(name)s, %(description)s, %(category)s,
                            %(unit_price)s, %(currency)s, %(weight)s, %(dimensions)s,
                            %(supplier_id)s, CURRENT_TIMESTAMP
                        )
                        ON CONFLICT (sku) DO UPDATE SET
                            name        = EXCLUDED.name,
                            description = EXCLUDED.description,
                            category    = EXCLUDED.category,
                            unit_price  = EXCLUDED.unit_price,
                            currency    = EXCLUDED.currency,
                            weight      = EXCLUDED.weight,
                            dimensions  = EXCLUDED.dimensions,
                            supplier_id = EXCLUDED.supplier_id,
                            updated_at  = CURRENT_TIMESTAMP
                        RETURNING (xmax = 0) AS is_insert
                    """, {
                        "sku":         product["sku"],
                        "name":        product["name"],
                        "description": product.get("description"),
                        "category":    product.get("category"),
                        "unit_price":  float(product["unit_price"]),
                        "currency":    product.get("currency", "USD"),
                        "weight":      product.get("weight"),
                        "dimensions":  product.get("dimensions"),
                        "supplier_id": int(product["supplier_id"]),
                    })
                    row = cur.fetchone()
                    if row and row[0]:
                        chunk_imported += 1
                    else:
                        chunk_updated += 1

                except Exception as exc:
                    # Rollback just this statement, not the whole transaction
                    conn.rollback()
                    chunk_errors.append({
                        "row": global_row,
                        "sku": sku,
                        "error": str(exc),
                    })

            # Commit the entire chunk in one transaction
            try:
                conn.commit()
            except Exception as exc:
                conn.rollback()
                logger.error(f"Chunk {chunk_idx + 1} commit failed: {exc}")
                # Mark all rows in this chunk as failed
                for row_idx, product in enumerate(chunk):
                    global_row = chunk_idx * CHUNK_SIZE + row_idx + 1
                    chunk_errors.append({
                        "row": global_row,
                        "sku": product.get("sku", f"ROW_{global_row}"),
                        "error": f"Chunk commit failed: {exc}",
                    })
                chunk_imported = 0
                chunk_updated = 0

    return chunk_imported, chunk_updated, chunk_errors


def _validate_product_row(product: dict, row_num: int) -> dict | None:
    """
    Validate a product dict before attempting a DB insert.

    Returns an error dict if invalid, None if valid.
    Keeping validation here (not in the DB) gives cleaner error messages.
    """
    errors = []

    if not product.get("sku"):
        errors.append("'sku' is required")
    elif len(str(product["sku"])) > 50:
        errors.append("'sku' must be 50 characters or fewer")

    if not product.get("name"):
        errors.append("'name' is required")

    if product.get("unit_price") is None:
        errors.append("'unit_price' is required")
    else:
        try:
            price = float(product["unit_price"])
            if price <= 0:
                errors.append("'unit_price' must be greater than 0")
        except (TypeError, ValueError):
            errors.append("'unit_price' must be a number")

    if not product.get("supplier_id"):
        errors.append("'supplier_id' is required")
    else:
        try:
            int(product["supplier_id"])
        except (TypeError, ValueError):
            errors.append("'supplier_id' must be an integer")

    if errors:
        return {
            "row": row_num,
            "sku": product.get("sku", f"ROW_{row_num}"),
            "error": "; ".join(errors),
        }
    return None