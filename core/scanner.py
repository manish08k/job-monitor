"""
core/scanner.py – Main orchestrator (v2).
Loads companies from DB, routes each to DynamicConnector,
classifies jobs, scores against resume, deduplicates, stores, notifies.
"""

from __future__ import annotations

import asyncio
import collections
from dataclasses import dataclass, field
from datetime import datetime

import aiohttp

from connectors.dynamic import DynamicConnector
from connectors.supplemental import AdzunaConnector, JoobleConnector, TheMuseConnector
from connectors.playwright_fallback import PlaywrightConnector
from connectors.base import ConnectorResult
from core.config import Config
from core.filters import job_passes_filters
from core.job_classifier import classify_job
from core.logger import get_logger
from core.resume_scorer import score_resume_against_jd
from notifications.telegram import TelegramNotifier
from storage.database import (
    get_active_companies, get_session, log_failure, log_history,
    mark_notified, save_scan_metric, update_company_scan, upsert_job,
)
from storage.models import ATSType, Job

log = get_logger("scanner")


@dataclass
class ScanStats:
    started_at: datetime = field(default_factory=datetime.utcnow)
    companies_scanned: int = 0
    jobs_found: int = 0
    jobs_added: int = 0
    failures: int = 0
    ats_distribution: dict = field(default_factory=dict)
    finished_at: datetime | None = None

    @property
    def duration_seconds(self) -> float:
        if self.finished_at:
            return (self.finished_at - self.started_at).total_seconds()
        return 0.0


class JobScanner:
    def __init__(self, config: Config, notifier: TelegramNotifier):
        self.config = config
        self.notifier = notifier
        self._sem = asyncio.Semaphore(config.scheduler.max_concurrent_connectors)

    async def run_scan(self) -> ScanStats:
        stats = ScanStats()
        log.info("scan_started")

        headers = {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
            "Accept": "application/json, text/plain, */*",
        }

        # Load companies from DB
        async with get_session() as session:
            companies = await get_active_companies(session)

        log.info("companies_loaded", count=len(companies))

        async with aiohttp.ClientSession(headers=headers) as http:
            connector = DynamicConnector(http, timeout=self.config.http.timeout_seconds)
            playwright = PlaywrightConnector(self.config)

            # Run all company scans concurrently under semaphore
            tasks = [self._scan_company(connector, playwright, c) for c in companies]

            # Add supplemental connectors
            tasks += [
                self._run_supplemental(AdzunaConnector(http, self.config)),
                self._run_supplemental(TheMuseConnector(http, self.config)),
                self._run_supplemental(JoobleConnector(http, self.config)),
            ]

            all_results: list[list[ConnectorResult]] = await asyncio.gather(
                *tasks, return_exceptions=False
            )

        stats.companies_scanned = len(companies)
        ats_counts: dict[str, int] = collections.defaultdict(int)

        new_jobs: list[Job] = []

        async with get_session() as session:
            for result_list in all_results:
                results = result_list if isinstance(result_list, list) else [result_list]
                for result in results:
                    if not isinstance(result, ConnectorResult):
                        continue

                    ats_counts[result.connector] += 1

                    if result.error:
                        stats.failures += 1
                        await log_failure(session, result.connector, result.company, result.error)
                        continue

                    for posting in result.jobs:
                        stats.jobs_found += 1

                        if not job_passes_filters(
                            posting.title, posting.location,
                            self.config.role_filters, self.config.location_filters,
                        ):
                            continue

                        # Classify
                        category = classify_job(posting.title)

                        # Resume scoring (only if resume_skills configured)
                        resume_score = None
                        missing_skills = None
                        resume_skills = getattr(self.config, "resume_skills", [])
                        if resume_skills and posting.description:
                            sr = score_resume_against_jd(resume_skills, posting.description)
                            resume_score = sr.match_pct
                            missing_skills = sr.missing_skills

                        job_dict = {
                            **posting.to_dict(),
                            "category": category,
                            "resume_score": resume_score,
                            "missing_skills": missing_skills,
                        }

                        try:
                            job, is_new = await upsert_job(session, job_dict)
                            await log_history(
                                session, result.connector, result.company,
                                job.fingerprint, "new" if is_new else "seen",
                            )
                            if is_new:
                                stats.jobs_added += 1
                                new_jobs.append(job)
                        except Exception as exc:
                            log.error("upsert_error", company=result.company, error=str(exc))

        stats.ats_distribution = dict(ats_counts)

        # Send Telegram notifications
        for job in new_jobs:
            sent = await self.notifier.notify_new_job(job)
            if sent:
                async with get_session() as session:
                    await mark_notified(session, job.id)
            await asyncio.sleep(0.3)

        stats.finished_at = datetime.utcnow()

        # Persist metrics
        async with get_session() as session:
            await save_scan_metric(session, {
                "started_at": stats.started_at,
                "finished_at": stats.finished_at,
                "duration_seconds": stats.duration_seconds,
                "companies_scanned": stats.companies_scanned,
                "jobs_found": stats.jobs_found,
                "jobs_added": stats.jobs_added,
                "failures": stats.failures,
                "ats_distribution": stats.ats_distribution,
            })

        log.info(
            "scan_finished",
            duration=round(stats.duration_seconds, 1),
            companies=stats.companies_scanned,
            found=stats.jobs_found,
            added=stats.jobs_added,
            failures=stats.failures,
        )

        await self.notifier.notify_run_summary(
            total_sources=stats.companies_scanned,
            total_scanned=stats.jobs_found,
            new_jobs=stats.jobs_added,
            failed_sources=stats.failures,
        )
        return stats

    async def _scan_company(self, connector: DynamicConnector,
                             playwright: PlaywrightConnector, company) -> list[ConnectorResult]:
        async with self._sem:
            result = await connector.fetch(company)

            # Fallback to Playwright if ATS unknown/playwright
            if result.error and company.ats_type in (ATSType.UNKNOWN, ATSType.PLAYWRIGHT):
                if company.careers_url:
                    pw_result = await playwright.fetch_jobs(company.name, company.careers_url)
                    if not pw_result.error:
                        return [pw_result]

            # Update company scan stats
            async with get_session() as session:
                if company.id:
                    await update_company_scan(
                        session, company.id,
                        jobs_found=len(result.jobs),
                        failed=bool(result.error),
                    )
            return [result]

    async def _run_supplemental(self, supp_connector) -> list[ConnectorResult]:
        async with self._sem:
            try:
                results = await supp_connector.fetch_jobs()
                return results if isinstance(results, list) else [results]
            except Exception as exc:
                log.warning("supplemental_error", connector=str(supp_connector.connector_type), error=str(exc))
                return []
