"""
Inventory Background Tasks

TASKS IN THIS MODULE:
1. check_low_stock_alerts  — scan one tenant for low stock, fire emails
2. send_low_stock_email    — send alert for a single product (retryable)
3. check_all_tenants_low_stock — scheduled task, runs across all tenants
"""

import logging
import emails
import os
from jinja2 import Environment, FileSystemLoader
from dotenv import load_dotenv
load_dotenv()
from typing import Optional

import psycopg2.extras
from celery.utils.log import get_task_logger

from app.core.celery_app import celery_app
from app.core.celery_db import task_session, task_tenant_session

logger = get_task_logger(__name__)

# Setup Jinja2 environment
env = Environment(loader=FileSystemLoader('app/templates/emails'))

# Task 1: Check low stock for a single tenant

@celery_app.task(
    name="app.tasks.inventory.check_low_stock_alerts",
    bind=True,
    max_retries=3,
    default_retry_delay=60,          # retry after 60 seconds
    soft_time_limit=120,             # warn after 2 minutes
    time_limit=180,                  # kill after 3 minutes
)
def check_low_stock_alerts(self, tenant_schema: str, tenant_name: str) -> dict:
    """
    Scan a tenant's inventory for items at or below their reorder point.

    Called:
    - After every inventory adjustment (triggered by inventory routes)
    - By check_all_tenants_low_stock (scheduled hourly)

    Args:
        tenant_schema: e.g., "tenant_acme_corporation"
        tenant_name:   Human-readable name for email subjects

    Returns:
        {
            "tenant": "...",
            "low_stock_count": N,
            "alerts_triggered": N,
            "items": [...]
        }
    """
    logger.info(f"[{tenant_schema}] Checking low stock alerts")

    try:
        with task_tenant_session(tenant_schema) as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute("""
                    SELECT
                        p.id          AS product_id,
                        p.name        AS product_name,
                        p.sku         AS sku,
                        i.quantity    AS quantity,
                        i.reserved_quantity,
                        i.reorder_point,
                        i.quantity - i.reserved_quantity AS available_quantity,
                        s.name        AS supplier_name,
                        s.email       AS supplier_email
                    FROM inventory i
                    JOIN products p ON p.id = i.product_id
                    JOIN suppliers s ON s.id = p.supplier_id
                    WHERE
                        (i.quantity - i.reserved_quantity) <= i.reorder_point
                        AND p.supplier_id IS NOT NULL
                    ORDER BY
                        (i.quantity - i.reserved_quantity) ASC
                """)
                low_stock_items = cur.fetchall()
    except Exception as exc:
        logger.error(f"[{tenant_schema}] DB error during low stock check: {exc}")
        raise self.retry(exc=exc)

    alerts_triggered = 0
    for item in low_stock_items:
        logger.warning(
            f"[{tenant_schema}] LOW STOCK: {item['product_name']} "
            f"(SKU: {item['sku']}) — "
            f"available={item['available_quantity']}, "
            f"reorder_point={item['reorder_point']}"
        )
        # Fire the email task — it runs independently with its own retry logic
        send_low_stock_email.apply_async(
            kwargs={
                "tenant_name": tenant_name,
                "product_name": item["product_name"],
                "sku": item["sku"],
                "available_quantity": item["available_quantity"],
                "reorder_point": item["reorder_point"],
                "supplier_name": item["supplier_name"],
                "supplier_email": item["supplier_email"],
            },
            queue="high",
        )
        alerts_triggered += 1

    logger.info(
        f"[{tenant_schema}] Low stock check complete — "
        f"{len(low_stock_items)} items below threshold, "
        f"{alerts_triggered} alerts triggered"
    )

    return {
        "tenant": tenant_name,
        "tenant_schema": tenant_schema,
        "low_stock_count": len(low_stock_items),
        "alerts_triggered": alerts_triggered,
        "items": [
            {
                "product_id": item["product_id"],
                "sku": item["sku"],
                "name": item["product_name"],
                "available": item["available_quantity"],
                "reorder_point": item["reorder_point"],
            }
            for item in low_stock_items
        ],
    }


# ── Task 2: Send a single low-stock alert email ───────────────────────────────

@celery_app.task(
    name="app.tasks.inventory.send_low_stock_email",
    bind=True,
    max_retries=3,
    default_retry_delay=30,
    # Exponential backoff: retry 1=30s, retry 2=60s, retry 3=120s
)

# Function to send low stock email to inventory manager/owner
def send_low_stock_email(
    self,
    tenant_name: str,
    product_name: str,
    sku: str,
    available_quantity: int,
    reorder_point: int,
    supplier_name: str,
    supplier_email: Optional[str],
) -> dict:
    """
    Send a low-stock alert email to the supplier (or internal team).

    RETRY LOGIC:
    If the SMTP call fails (network blip, rate limit), Celery automatically
    retries up to max_retries times. Each retry waits longer than the last
    (exponential backoff via countdown = 30 * 2 ** self.request.retries).

    Args:
        All args are plain JSON-serialisable types (str, int) — no
        SQLAlchemy objects. Celery tasks must only pass serialisable data.
    """
    try:
        status = "CRITICAL" if available_quantity <= 0 else "LOW STOCK"
        # 1. Load and render the template
        template = env.get_template('low_stock_email.html')
        html_content = template.render(
            tenant_name=tenant_name,
            product_name=product_name,
            sku=sku,
            status=status,
            available_quantity=available_quantity,
            reorder_point=reorder_point,
            supplier_name=supplier_name
        )
        
        # 2. Prepare the message
        message = emails.Message(
            subject=f"[{status}] {product_name} Alert",
            html=html_content, 
            mail_from=("Inventory System", os.environ.get("SMTP_USER")),
        )

        # 3. SMTP settings
        smtp_settings = {
            "host": os.environ.get("SMTP_SERVER", "smtp.gmail.com"),
            "port": int(os.environ.get("SMTP_PORT", 587)),
            "tls": True,
            "user": os.environ.get("SMTP_USER"),
            "password": os.environ.get("SMTP_PASSWORD"),
        }

        recipients = [os.environ.get("SMTP_TO_EMAIL")]
        if supplier_email:
            recipients.append(supplier_email)
        response = message.send(to=recipients, smtp=smtp_settings)
        if response.status_code not in (200, 250):
            raise Exception(f"SMTP error: {response.status_code}")

        # Simulate the email by logging it
        logger.info(f"Email sent for {sku}")

        return {
            "status": "sent",
            "recipient": recipients,
            "subject": f"[{status}] {product_name} Alert",
            "attempt": self.request.retries + 1,
        }

    except Exception as exc:
        logger.warning(
            f"Email send failed (attempt {self.request.retries + 1}): {exc}"
        )
        # Exponential backoff: 30s → 60s → 120s
        countdown = 30 * (2 ** self.request.retries)
        raise self.retry(exc=exc, countdown=countdown)


# Task 3: Scheduled — check ALL active tenants

@celery_app.task(
    name="app.tasks.inventory.check_all_tenants_low_stock",
    max_retries=1,
    time_limit=600,   # 10 minutes max (scales with tenant count)
)
def check_all_tenants_low_stock() -> dict:
    """
    Hourly scheduled task — fire check_low_stock_alerts for every tenant.

    Triggered by Celery Beat (see beat_schedule in celery_config.py).
    Does NOT do the checking itself — it fans out to per-tenant tasks,
    each running independently with their own retry logic.

    FAN-OUT PATTERN:
    1 scheduler task  →  N per-tenant tasks  →  M email tasks

    This scales naturally — adding 100 more tenants doesn't slow this
    task down, it just creates 100 more parallel sub-tasks.
    """
    logger.info("Starting hourly low-stock check across all tenants")

    with task_session() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT schema_name, name
                FROM public.tenants
                WHERE is_active = TRUE
                ORDER BY id
            """)
            tenants = cur.fetchall()

    dispatched = 0
    for row in tenants:
        check_low_stock_alerts.apply_async(
            kwargs={
                "tenant_schema": row["schema_name"],
                "tenant_name": row["name"],
            },
            queue="high",
        )
        dispatched += 1
        logger.info(f"  Dispatched check for: {row['name']} ({row['schema_name']})")

    logger.info(f"Hourly check dispatched to {dispatched} tenants")
    return {"tenants_checked": dispatched}