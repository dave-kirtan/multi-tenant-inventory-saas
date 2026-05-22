"""
Celery Configuration

QUEUE DESIGN 
────────────────────────────────────────────────────────────────────────
Queue         Priority  Workers  Tasks
────────────────────────────────────────────────────────────────────────
high          High      2        Stock alerts (time-sensitive)
default       Normal    1        Reports, general tasks
bulk          Low       1        Imports (slow, can wait)
────────────────────────────────────────────────────────────────────────
"""

import os


class CeleryConfig:
    # ── Broker & Backend ──────────────────────────────────────────────────────
    # Broker: where tasks are SENT (message queue)
    # Backend: where results are STORED (for polling)

    broker_url: str = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    result_backend: str = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    worker_pool="gevent"

    # ── Serialisation ─────────────────────────────────────────────────────────
    # JSON is human-readable and language-agnostic.
    # Never use pickle — it executes arbitrary Python on the worker (RCE risk).

    task_serializer: str = "json"
    result_serializer: str = "json"
    accept_content: list = ["json"]

    # ── Result storage ────────────────────────────────────────────────────────
    # Store results for 24 hours. After that, polling returns PENDING
    # (which the client should treat as "result expired, re-run if needed").

    result_expires: int = 60 * 60 * 24   # 24 hours in seconds

    # ── Task behaviour ────────────────────────────────────────────────────────
    # Track start time in addition to completion time.
    # Useful for detecting stuck tasks ("started 10 mins ago, still running").

    task_track_started: bool = True

    # Send a task_failure signal when a task raises an unhandled exception.
    # Celery logs the full traceback.
    task_acks_late: bool = True

    # If a worker crashes mid-task, requeue the task (don't lose it).
    # Only safe if your tasks are idempotent (safe to run twice).
    worker_prefetch_multiplier: int = 1   # One task at a time per worker process

    # ── Timezone ─────────────────────────────────────────────────────────────
    enable_utc: bool = True
    timezone: str = "UTC"

    # ── Queue definitions ─────────────────────────────────────────────────────
    from kombu import Queue

    task_queues: tuple = (
        Queue("high",    routing_key="high"),
        Queue("default", routing_key="default"),
        Queue("bulk",    routing_key="bulk"),
    )
    task_default_queue: str = "default"
    task_default_routing_key: str = "default"

    # ── Task routing ──────────────────────────────────────────────────────────
    # Maps task names to queues. Tasks not listed here go to task_default_queue.

    task_routes: dict = {
        # High priority — stock alerts are time-sensitive
        "app.tasks.inventory.check_low_stock_alerts":  {"queue": "high"},
        "app.tasks.inventory.send_low_stock_email":    {"queue": "high"},

        # Normal priority
        "app.tasks.reports.generate_inventory_report": {"queue": "default"},

        # Bulk operations — low priority, slow
        "app.tasks.imports.bulk_import_products":      {"queue": "bulk"},
    }

    # ── Beat scheduler (periodic tasks) ───────────────────────────────────────
    # Celery Beat is a separate process that triggers tasks on a schedule.
    # The schedule below checks ALL active tenants for low stock every hour.

    from celery.schedules import crontab

    beat_schedule: dict = {
        "hourly-low-stock-check": {
            "task": "app.tasks.inventory.check_all_tenants_low_stock",
            "schedule": crontab(minute=0),          # top of every hour
            "options": {"queue": "high"},
        },
        "daily-inventory-report": {
            "task": "app.tasks.reports.generate_daily_reports",
            "schedule": crontab(hour=6, minute=0),  # 06:00 UTC every day
            "options": {"queue": "default"},
        },
    }