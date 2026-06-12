"""
connectors/lever.py – Lever public posting API connector.
Endpoint: https://api.lever.co/v0/postings/{company}
"""

from __future__ import annotations

import asyncio

import aiohttp

from connectors.base import BaseConnector, ConnectorResult, JobPosting
from core.config import Config


class LeverConnector(BaseConnector):
    connector_type = "lever"
    BASE_URL = "https://api.lever.co/v0/postings/{slug}"

    def __init__(self, session: aiohttp.ClientSession, config: Config):
        super().__init__(session)
        self.companies = config.lever_companies

    async def fetch_jobs(self) -> list[ConnectorResult]:
        tasks = [self._fetch_company(c) for c in self.companies]
        return await asyncio.gather(*tasks, return_exceptions=False)

    async def _fetch_company(self, company_cfg: dict) -> ConnectorResult:
        company = company_cfg["company"]
        slug = company_cfg["slug"]
        url = self.BASE_URL.format(slug=slug)
        result = ConnectorResult(connector=self.connector_type, company=company)

        try:
            # Lever returns a JSON array
            postings: list[dict] = await self._get_json(url)
            if not isinstance(postings, list):
                postings = []

            for p in postings:
                title = p.get("text", "")
                categories = p.get("categories", {}) or {}
                location = categories.get("location", "") or p.get("workplaceType", "")
                posting_url = p.get("hostedUrl", "") or p.get("applyUrl", "")
                job_id = p.get("id", "")
                created_at = p.get("createdAt", 0)

                # Convert epoch ms to date string
                posted_date = ""
                if created_at:
                    from datetime import datetime
                    posted_date = datetime.utcfromtimestamp(created_at / 1000).strftime("%Y-%m-%d")

                result.jobs.append(JobPosting(
                    company=company,
                    title=title,
                    location=location,
                    url=posting_url,
                    posted_date=posted_date,
                    employment_type=p.get("commitmentType") or categories.get("commitment", ""),
                    job_id=f"lv_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("lever_error", company=company, error=str(exc))

        return result
