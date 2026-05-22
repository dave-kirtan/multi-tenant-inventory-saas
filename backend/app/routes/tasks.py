"""
Task & Report Routes

These routes are the HTTP interface to Celery:
  - Trigger a background task (returns job_id immediately)
  - Poll task status (returns PENDING / PROGRESS / SUCCESS / FAILURE)
  - Trigger bulk imports

RESPONSE LIFECYCLE:
  POST /api/reports/inventory
  → 202 Accepted  { job_id: "abc123", status: "pending" }

  GET /api/tasks/abc123/status
  → 200 OK  { status: "PENDING" }          ← task queued, not started yet
  → 200 OK  { status: "PROGRESS", ... }    ← worker executing
  → 200 OK  { status: "SUCCESS", result: { ... full report ... } }
  → 200 OK  { status: "FAILURE", error: "..." }
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from celery.result import AsyncResult
from typing import Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from app.core.dependencies import get_db, get_current_user, require_role, get_tenant_db
from app.core.celery_app import celery_app
from app.models.users import User, UserRole
from app.tasks.inventory import check_low_stock_alerts
from app.tasks.reports import generate_inventory_report
from app.tasks.imports import bulk_import_products

router = APIRouter(prefix="/tasks", tags=["Tasks & Reports"])

# Response schemas 

class TaskAccepted(BaseModel):
    """Returned when a task is queued — client uses job_id to poll status."""
    job_id: str
    status: str = "pending"
    message: str
    poll_url: str


class TaskStatus(BaseModel):
    """Current state of a background task."""
    job_id: str
    status: str                       # PENDING | PROGRESS | SUCCESS | FAILURE
    progress: Optional[dict] = None   # present during PROGRESS state
    result: Optional[Any] = None      # present when SUCCESS
    error: Optional[str] = None       # present when FAILURE


class BulkImportRequest(BaseModel):
    """Request body for bulk product import."""
    products: list[dict] = Field(
        ...,
        min_length=1,
        max_length=10_000,
        description="List of product dicts. Max 10,000 per request.",
    )

# Task status polling (universal) 

@router.get("/{job_id}/status", response_model=TaskStatus)
async def get_task_status(
    job_id: str,
    current_user: User = Depends(get_current_user),
):
    """
    Poll the status of any background task by its job_id.

    **Requires:** Any authenticated user

    **States:**
    - `PENDING`  — task is queued but not yet started
    - `PROGRESS` — task is executing (includes progress metadata)
    - `SUCCESS`  — task completed, `result` field contains the output
    - `FAILURE`  — task failed, `error` field contains the reason

    **Returns:** TaskStatus object

    **Polling:** Check every 2–5 seconds until `status` is SUCCESS or FAILURE.
    """
    task_result = AsyncResult(job_id, app=celery_app)

    response = TaskStatus(job_id=job_id, status=task_result.status)

    if task_result.status == "PROGRESS":
        response.progress = task_result.info

    elif task_result.status == "SUCCESS":
        response.result = task_result.result

    elif task_result.status == "FAILURE":
        response.error = str(task_result.info)

    return response

# Inventory alert routes 

@router.post("/inventory/check-low-stock", response_model=TaskAccepted, status_code=202)
async def trigger_low_stock_check(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.MANAGER)),
):
    """
    Manually trigger a low-stock check for your tenant.

    **Requires:** MANAGER role

    Normally this runs automatically after every inventory adjustment.
    Use this endpoint to trigger an immediate check on demand.

    **Returns:** job_id to poll for results.
    """
    # Fetch tenant info to pass to the task
    result = await session.execute(text("""
        SELECT schema_name, name FROM public.tenants WHERE id = :tid
    """), {"tid": current_user.tenant_id})
    tenant = result.fetchone()

    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    task = check_low_stock_alerts.apply_async(
        kwargs={
            "tenant_schema": tenant.schema_name,
            "tenant_name": tenant.name,
        },
        queue="high",
    )

    return TaskAccepted(
        job_id=task.id,
        message=f"Low stock check queued for {tenant.name}",
        poll_url=f"/api/tasks/{task.id}/status",
    )

# Report routes 

@router.post("/reports/inventory", response_model=TaskAccepted, status_code=202)
async def generate_report(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.MANAGER)),
):
    """
    Generate a full inventory report for your tenant.

    **Requires:** MANAGER role

    The report includes:
    - Total inventory value and product count
    - Low-stock items list
    - Breakdown by category and supplier
    - Top 10 most valuable items

    **Returns:** job_id — poll `/api/tasks/{job_id}/status` for the result.

    Generation typically takes 1–10 seconds depending on data volume.
    """
    result = await session.execute(text("""
        SELECT schema_name, name FROM public.tenants WHERE id = :tid
    """), {"tid": current_user.tenant_id})
    tenant = result.fetchone()

    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    task = generate_inventory_report.apply_async(
        kwargs={
            "tenant_schema": tenant.schema_name,
            "tenant_name": tenant.name,
        },
        queue="default",
    )

    return TaskAccepted(
        job_id=task.id,
        message=f"Inventory report queued for {tenant.name}",
        poll_url=f"/api/tasks/{task.id}/status",
    )

# Bulk import routes 

@router.post("/products/bulk-import", response_model=TaskAccepted, status_code=202)
async def bulk_import(
    body: BulkImportRequest,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.MANAGER)),
):
    """
    Bulk import products into your tenant.

    **Requires:** MANAGER role

    **Request body:**
    ```json
    {
      "products": [
        {
          "sku": "PROD-001",
          "name": "Widget A",
          "unit_price": 9.99,
          "supplier_id": 1,
          "category": "Widgets",
          "description": "Optional description"
        }
      ]
    }
    ```

    **Limits:** Max 10,000 products per request.

    **Behaviour:**
    - Existing SKUs are UPDATED (safe to re-import the same file)
    - New SKUs are INSERTED
    - Validation errors per row are collected and returned in the result

    **Returns:** job_id — poll `/api/tasks/{job_id}/status` for progress and results.
    """
    result = await session.execute(text("""
        SELECT schema_name, name FROM public.tenants WHERE id = :tid
    """), {"tid": current_user.tenant_id})
    tenant = result.fetchone()

    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    task = bulk_import_products.apply_async(
        kwargs={
            "tenant_schema": tenant.schema_name,
            "tenant_name": tenant.name,
            "products": body.products,
        },
        queue="bulk",
    )

    return TaskAccepted(
        job_id=task.id,
        message=(
            f"Bulk import queued for {tenant.name} — "
            f"{len(body.products)} products to process"
        ),
        poll_url=f"/api/tasks/{task.id}/status",
    )