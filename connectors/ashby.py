"""
connectors/ashby.py – Ashby public job board API connector.
Endpoint: https://api.ashbyhq.com/posting-api/job-board/{subdomain}
"""

from __future__ import annotations

import asyncio

import aiohttp

from connectors.base import BaseConnector, ConnectorResult, JobPosting
from core.config import Config


class AshbyConnector(BaseConnector):
    connector_type = "ashby"
    BASE_URL = "https://api.ashbyhq.com/posting-api/job-board/{subdomain}"

    def __init__(self, session: aiohttp.ClientSession, config: Config):
        super().__init__(session)
        self.companies = config.ashby_companies

    async def fetch_jobs(self) -> list[ConnectorResult]:
        tasks = [self._fetch_company(c) for c in self.companies]
        return await asyncio.gather(*tasks, return_exceptions=False)

    async def _fetch_company(self, company_cfg: dict) -> ConnectorResult:
        company = company_cfg["company"]
        subdomain = company_cfg["subdomain"]
        url = self.BASE_URL.format(subdomain=subdomain)
        result = ConnectorResult(connector=self.connector_type, company=company)

        try:
            data: dict = await self._get_json(url)
            postings = data.get("jobs", []) or []

            for p in postings:
                title = p.get("title", "")
                location_name = ""
                loc_info = p.get("location")
                if isinstance(loc_info, str):
                    location_name = loc_info
                elif isinstance(loc_info, dict):
                    location_name = loc_info.get("name", "")
                elif p.get("locationName"):
                    location_name = p["locationName"]

                posting_url = p.get("jobUrl") or p.get("applyUrl") or ""
                job_id = p.get("id") or p.get("externalLink", "")
                published_at = p.get("publishedDate") or p.get("createdAt", "")
                employment_type = p.get("employmentType", "")

                result.jobs.append(JobPosting(
                    company=company,
                    title=title,
                    location=location_name,
                    url=posting_url,
                    posted_date=published_at[:10] if published_at else "",
                    employment_type=employment_type,
                    job_id=f"ash_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("ashby_error", company=company, error=str(exc))

        return result
