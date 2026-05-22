"""
Report Generation Background Tasks

TASKS IN THIS MODULE:
1. generate_inventory_report — full inventory summary for one tenant
2. generate_daily_reports    — scheduled: runs #1 for all active tenants
"""

import logging
from datetime import datetime, timezone

import psycopg2.extras
from celery.utils.log import get_task_logger

from app.core.celery_app import celery_app
from app.core.celery_db import task_session, task_tenant_session

logger = get_task_logger(__name__)


# Task 1: Generate inventory report for one tenant

@celery_app.task(
    name="app.tasks.reports.generate_inventory_report",
    bind=True,
    max_retries=2,
    default_retry_delay=30,
    soft_time_limit=300,   # warn after 5 minutes
    time_limit=360,        # kill after 6 minutes
)
def generate_inventory_report(self, tenant_schema: str, tenant_name: str) -> dict:
    """
    Generate a comprehensive inventory report for one tenant.

    Report includes:
    - Total product count and combined inventory value
    - Low-stock items (below reorder point)
    - Per-category breakdown
    - Per-supplier breakdown with their product count and stock value
    - Top 10 most valuable inventory items

    Args:
        tenant_schema: e.g. "tenant_acme_corporation"
        tenant_name:   Human-readable name for the report header

    Returns:
        Full report dict — stored in Redis, retrieved via task ID.
    """
    logger.info(f"[{tenant_schema}] Generating inventory report")

    # Update task state so the progress endpoint shows "GENERATING"
    self.update_state(
        state="PROGRESS",
        meta={"step": "querying database", "tenant": tenant_name},
    )

    try:
        with task_tenant_session(tenant_schema) as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:

                # ── Summary statistics ────────────────────────────────────────
                cur.execute("""
                    SELECT
                        COUNT(DISTINCT p.id)                            AS total_products,
                        COUNT(DISTINCT i.id)                            AS total_inventory_records,
                        COALESCE(SUM(i.quantity * p.unit_price), 0)     AS total_inventory_value,
                        COALESCE(SUM(i.quantity), 0)                    AS total_units,
                        COALESCE(SUM(i.reserved_quantity), 0)           AS total_reserved,
                        COUNT(DISTINCT s.id)                            AS total_suppliers,
                        SUM(
                            CASE WHEN (i.quantity - i.reserved_quantity) <= i.reorder_point
                            THEN 1 ELSE 0 END
                        )                                               AS low_stock_count
                    FROM products p
                    LEFT JOIN inventory i ON i.product_id = p.id
                    LEFT JOIN suppliers s ON s.id = p.supplier_id
                """)
                summary = dict(cur.fetchone())

                # ── Low stock items ───────────────────────────────────────────
                cur.execute("""
                    SELECT
                        p.sku,
                        p.name,
                        p.category,
                        i.quantity,
                        i.reserved_quantity,
                        i.quantity - i.reserved_quantity  AS available,
                        i.reorder_point,
                        p.unit_price,
                        s.name AS supplier_name
                    FROM inventory i
                    JOIN products p ON p.id = i.product_id
                    JOIN suppliers s ON s.id = p.supplier_id
                    WHERE (i.quantity - i.reserved_quantity) <= i.reorder_point
                    ORDER BY available ASC
                    LIMIT 50
                """)
                low_stock = [dict(r) for r in cur.fetchall()]

                # ── Category breakdown ────────────────────────────────────────
                cur.execute("""
                    SELECT
                        COALESCE(p.category, 'Uncategorised') AS category,
                        COUNT(p.id)                           AS product_count,
                        COALESCE(SUM(i.quantity), 0)          AS total_units,
                        COALESCE(SUM(i.quantity * p.unit_price), 0) AS total_value
                    FROM products p
                    LEFT JOIN inventory i ON i.product_id = p.id
                    GROUP BY p.category
                    ORDER BY total_value DESC
                """)
                categories = [dict(r) for r in cur.fetchall()]

                # Supplier breakdown
                cur.execute("""
                    SELECT
                        s.name                                          AS supplier_name,
                        s.is_active,
                        COUNT(p.id)                                     AS product_count,
                        COALESCE(SUM(i.quantity), 0)                    AS total_units,
                        COALESCE(SUM(i.quantity * p.unit_price), 0)     AS total_value,
                        SUM(
                            CASE WHEN (i.quantity - i.reserved_quantity) <= i.reorder_point
                            THEN 1 ELSE 0 END
                        )                                               AS low_stock_count
                    FROM suppliers s
                    LEFT JOIN products p  ON p.supplier_id = s.id
                    LEFT JOIN inventory i ON i.product_id = p.id
                    GROUP BY s.id, s.name, s.is_active
                    ORDER BY total_value DESC
                """)
                suppliers = [dict(r) for r in cur.fetchall()]

                # Top 10 most valuable items
                cur.execute("""
                    SELECT
                        p.sku,
                        p.name,
                        p.unit_price,
                        i.quantity,
                        i.quantity * p.unit_price AS total_value,
                        s.name AS supplier_name
                    FROM inventory i
                    JOIN products p ON p.id = i.product_id
                    JOIN suppliers s ON s.id = p.supplier_id
                    ORDER BY total_value DESC
                    LIMIT 10
                """)
                top_items = [dict(r) for r in cur.fetchall()]

    except Exception as exc:
        logger.error(f"[{tenant_schema}] Report generation failed: {exc}")
        raise self.retry(exc=exc)

    report = {
        "tenant": tenant_name,
        "tenant_schema": tenant_schema,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "total_products": int(summary["total_products"] or 0),
            "total_inventory_records": int(summary["total_inventory_records"] or 0),
            "total_inventory_value": float(summary["total_inventory_value"] or 0),
            "total_units": int(summary["total_units"] or 0),
            "total_reserved": int(summary["total_reserved"] or 0),
            "total_suppliers": int(summary["total_suppliers"] or 0),
            "low_stock_count": int(summary["low_stock_count"] or 0),
        },
        "low_stock_items": [
            {
                "sku": item["sku"],
                "name": item["name"],
                "category": item["category"],
                "available": int(item["available"] or 0),
                "reorder_point": int(item["reorder_point"] or 0),
                "unit_price": float(item["unit_price"] or 0),
                "supplier": item["supplier_name"],
            }
            for item in low_stock
        ],
        "category_breakdown": [
            {
                "category": c["category"],
                "product_count": int(c["product_count"] or 0),
                "total_units": int(c["total_units"] or 0),
                "total_value": float(c["total_value"] or 0),
            }
            for c in categories
        ],
        "supplier_breakdown": [
            {
                "supplier": s["supplier_name"],
                "active": s["is_active"],
                "product_count": int(s["product_count"] or 0),
                "total_units": int(s["total_units"] or 0),
                "total_value": float(s["total_value"] or 0),
                "low_stock_count": int(s["low_stock_count"] or 0),
            }
            for s in suppliers
        ],
        "top_10_by_value": [
            {
                "sku": item["sku"],
                "name": item["name"],
                "unit_price": float(item["unit_price"] or 0),
                "quantity": int(item["quantity"] or 0),
                "total_value": float(item["total_value"] or 0),
                "supplier": item["supplier_name"],
            }
            for item in top_items
        ],
    }

    logger.info(
        f"[{tenant_schema}] Report complete — "
        f"{report['summary']['total_products']} products, "
        f"value=${report['summary']['total_inventory_value']:,.2f}"
    )
    return report


# Task 2: Scheduled — daily reports for all tenants

@celery_app.task(
    name="app.tasks.reports.generate_daily_reports",
    max_retries=1,
    time_limit=900,   # 15 minutes
)
def generate_daily_reports() -> dict:
    """
    Daily scheduled task (06:00 UTC) — generate inventory reports for
    all active tenants.

    Each tenant report runs as an independent sub-task so a single slow
    tenant doesn't block the others.

    The job_ids returned here can be stored (e.g., in a reports table)
    so administrators can retrieve the results later.
    """
    logger.info("Starting daily inventory report generation for all tenants")

    with task_session() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT schema_name, name
                FROM public.tenants
                WHERE is_active = TRUE
                ORDER BY id
            """)
            tenants = cur.fetchall()

    job_ids = {}

    for row in tenants:
        result = generate_inventory_report.apply_async(
            kwargs={
                "tenant_schema": row["schema_name"],
                "tenant_name": row["name"],
            },
            queue="default",
        )
        job_ids[row["name"]] = result.id
        logger.info(f"  Report queued for {row['name']}: job_id={result.id}")

    logger.info(f"Daily reports queued for {len(tenants)} tenants")
    return {"tenants": len(tenants), "job_ids": job_ids}