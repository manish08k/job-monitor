"""
utils/health.py – /health, /metrics, /companies endpoints.
"""

from __future__ import annotations

import time
from datetime import datetime

from aiohttp import web

from core.logger import get_logger
from storage.database import get_daily_stats, get_scan_metrics_summary, get_session
from storage.models import Company, Job
from sqlalchemy import func, select

log = get_logger("health")
_start_time = time.monotonic()


async def health_handler(request: web.Request) -> web.Response:
    return web.json_response({
        "status": "ok",
        "version": "2.0.0",
        "uptime_seconds": round(time.monotonic() - _start_time, 1),
        "timestamp": datetime.utcnow().isoformat(),
    })


async def metrics_handler(request: web.Request) -> web.Response:
    try:
        async with get_session() as session:
            total_jobs = (await session.execute(select(func.count(Job.id)))).scalar() or 0
            total_companies = (await session.execute(select(func.count(Company.id)).where(Company.active == True))).scalar() or 0
            perf = await get_scan_metrics_summary(session)
        return web.json_response({
            "status": "ok",
            "total_jobs": total_jobs,
            "active_companies": total_companies,
            "uptime_seconds": round(time.monotonic() - _start_time, 1),
            **perf,
        })
    except Exception as exc:
        return web.json_response({"status": "error", "error": str(exc)}, status=500)


async def stats_handler(request: web.Request) -> web.Response:
    try:
        async with get_session() as session:
            stats = await get_daily_stats(session)
        return web.json_response(stats)
    except Exception as exc:
        return web.json_response({"status": "error", "error": str(exc)}, status=500)


async def start_health_server(host: str = "0.0.0.0", port: int = 8080):
    app = web.Application()
    app.router.add_get("/health",   health_handler)
    app.router.add_get("/metrics",  metrics_handler)
    app.router.add_get("/stats",    stats_handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host, port)
    await site.start()
    log.info("health_server_started", host=host, port=port)
    return runner
