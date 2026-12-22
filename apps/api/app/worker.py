"""Scheduled ingestion. Each source has its own interval; the worker wakes every 30 minutes and runs what is due."""

import asyncio
import logging
from datetime import UTC, datetime, timedelta

from arq import cron
from arq.connections import RedisSettings
from sqlalchemy import delete

from app.core.config import settings
from app.core.db import SessionLocal
from app.ingestion.runner import due, run_all
from app.models import AuditLog

logging.basicConfig(level=logging.INFO, format="%(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)


def _refresh() -> int:
    with SessionLocal() as db:
        db.execute(delete(AuditLog).where(AuditLog.at < datetime.now(UTC) - timedelta(days=settings().retention_days_audit)))
        db.commit()
        ids = due(db)
        return len(run_all(db, ids)) if ids else 0


async def refresh(_ctx) -> int:
    return await asyncio.to_thread(_refresh)


class Worker:
    functions = [refresh]
    cron_jobs = [cron(refresh, minute={0, 30}, run_at_startup=True, timeout=1500, unique=True)]
    redis_settings = RedisSettings.from_dsn(settings().redis_url)
    job_timeout = 1500
    max_jobs = 1
