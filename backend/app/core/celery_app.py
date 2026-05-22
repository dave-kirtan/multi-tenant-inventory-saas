"""
Celery Application Instance

THREE PROCESSES RUNNING SIMULTANEOUSLY:
  1. uvicorn app.main:app          (FastAPI — receives HTTP requests)
  2. celery -A app.core.celery_app worker  (Celery — executes tasks)
  3. redis-server                  (Redis — message broker + result store)
"""
from gevent import monkey
monkey.patch_all()
from celery import Celery
from app.core.celery_config import CeleryConfig

# Create the Celery instance 
# The first argument ("app") is the name used in log output and task names.

celery_app = Celery("saas_inventory")

# Apply all configuration from the config class
celery_app.config_from_object(CeleryConfig)

celery_app.conf.update(
    worker_pool='gevent', 
)

# Auto-discover tasks 
# Add new task modules here as the project grows.

celery_app.autodiscover_tasks([
    "app.tasks.inventory",
    "app.tasks.reports",
    "app.tasks.imports",
])