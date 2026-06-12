"""
core/scheduler.py – APScheduler with scan, daily summary, and discovery jobs.
"""

from __future__ import annotations

import asyncio

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from core.config import Config
from core.logger import get_logger
from core.scanner import JobScanner
from notifications.telegram import TelegramNotifier
from storage.database import get_daily_stats, get_session, upsert_company
from storage.models import ATSType

log = get_logger("scheduler")


class JobMonitorScheduler:
    def __init__(self, config: Config, scanner: JobScanner, notifier: TelegramNotifier):
        self.config = config
        self.scanner = scanner
        self.notifier = notifier
        self._scheduler = AsyncIOScheduler(timezone="UTC")

    def setup(self):
        # Main scan every N hours
        self._scheduler.add_job(
            self._run_scan_job,
            trigger=IntervalTrigger(hours=self.config.scheduler.interval_hours),
            id="job_scan", name="Full Job Scan",
            replace_existing=True, max_instances=1, coalesce=True,
        )
        # Daily summary
        self._scheduler.add_job(
            self._send_daily_summary,
            trigger=CronTrigger(hour=self.config.telegram.daily_summary_hour, minute=0),
            id="daily_summary", replace_existing=True, max_instances=1,
        )
        # Company discovery – once per day at 3 AM UTC
        self._scheduler.add_job(
            self._run_company_discovery,
            trigger=CronTrigger(hour=3, minute=0),
            id="company_discovery", replace_existing=True, max_instances=1,
        )
        # ATS resolution for unknown companies – every 6 hours
        self._scheduler.add_job(
            self._run_ats_resolution,
            trigger=IntervalTrigger(hours=6),
            id="ats_resolution", replace_existing=True, max_instances=1,
        )

    async def start(self):
        self.setup()
        self._scheduler.start()
        log.info("scheduler_started", interval_hours=self.config.scheduler.interval_hours)
        await self._run_scan_job()

    async def stop(self):
        self._scheduler.shutdown(wait=False)
        await self.notifier.close()

    async def _run_scan_job(self):
        try:
            await self.scanner.run_scan()
        except Exception as exc:
            log.error("scan_job_error", error=str(exc))
            await self.notifier.notify_error(f"Scan failed: {exc}")

    async def _send_daily_summary(self):
        try:
            async with get_session() as session:
                stats = await get_daily_stats(session)
            await self.notifier.notify_daily_summary(stats)
        except Exception as exc:
            log.error("daily_summary_error", error=str(exc))

    async def _run_company_discovery(self):
        """Discover new companies and persist them to DB."""
        import aiohttp
        from core.company_discovery import run_all_discovery
        from storage.models import CompanyCategory
        try:
            async with aiohttp.ClientSession() as session:
                discovered = await run_all_discovery(session)
            added = 0
            async with get_session() as db:
                for c in discovered:
                    slug = c["name"].lower().replace(" ", "-")
                    _, is_new = await upsert_company(db, {
                        "name": c["name"],
                        "slug": slug,
                        "category": c.get("category", CompanyCategory.OTHER),
                        "ats_type": ATSType.UNKNOWN,
                        "website": c.get("website", ""),
                        "source": c.get("source", "discovery"),
                        "active": True,
                    })
                    if is_new:
                        added += 1
            log.info("company_discovery_done", discovered=len(discovered), new=added)
            await self.notifier.send_message(
                f"🔍 <b>Company Discovery Complete</b>\n"
                f"Discovered: {len(discovered)} | New to DB: {added}"
            )
        except Exception as exc:
            log.error("company_discovery_error", error=str(exc))

    async def _run_ats_resolution(self):
        """Resolve ATS type for companies that are still UNKNOWN."""
        import aiohttp
        from core.ats_resolver import CareerPageResolver
        from storage.database import get_companies_needing_ats_resolution
        from storage.models import Company
        from sqlalchemy import update

        try:
            async with get_session() as db:
                companies = await get_companies_needing_ats_resolution(db)

            if not companies:
                return

            log.info("ats_resolution_start", count=len(companies))
            async with aiohttp.ClientSession() as http:
                resolver = CareerPageResolver(http)
                resolved = 0
                for company in companies[:50]:   # cap per run to avoid hammering
                    result = await resolver.resolve(
                        company.name,
                        company.website or "",
                        company.slug or "",
                    )
                    async with get_session() as db:
                        await db.execute(
                            update(Company)
                            .where(Company.id == company.id)
                            .values(
                                ats_type=result.ats_type,
                                ats_identifier=result.ats_identifier,
                                careers_url=result.careers_url,
                            )
                        )
                    resolved += 1
                    await asyncio.sleep(0.5)   # be polite

            log.info("ats_resolution_done", resolved=resolved)
        except Exception as exc:
            log.error("ats_resolution_error", error=str(exc))
