"""Scheduled ingestion. Each source has its own interval; the worker wakes every three hours and runs what is due.

No source is read more often than every six hours, and each visit wakes a hosted database that sleeps when idle."""

import asyncio
import logging

from arq import cron
from arq.connections import RedisSettings

from app.core.config import settings
from app.ingestion import runner

logging.basicConfig(level=logging.INFO, format="%(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)


async def refresh(_ctx) -> int:
    return await asyncio.to_thread(runner.refresh)


class Worker:
    functions = [refresh]
    cron_jobs = [cron(refresh, hour=set(range(0, 24, 3)), minute=0, run_at_startup=True, timeout=1500, unique=True)]
    redis_settings = RedisSettings.from_dsn(settings().redis_url)
    job_timeout = 1500
    max_jobs = 1
