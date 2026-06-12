"""
connectors/workday.py – Workday career site API connector.
Uses the undocumented but stable public search endpoint.
"""

from __future__ import annotations

import asyncio

import aiohttp

from connectors.base import BaseConnector, ConnectorResult, JobPosting
from core.config import Config

# Workday URL template for the JSON search API
_WD_SEARCH_URL = (
    "https://{subdomain}.wd1.myworkdayjobs.com/wday/cxs/{subdomain}"
    "/External/jobs"
)

_DEFAULT_PAYLOAD = {
    "appliedFacets": {},
    "limit": 100,
    "offset": 0,
    "searchText": "",
}


class WorkdayConnector(BaseConnector):
    connector_type = "workday"

    def __init__(self, session: aiohttp.ClientSession, config: Config):
        super().__init__(session)
        self.companies = config.workday_companies

    async def fetch_jobs(self) -> list[ConnectorResult]:
        tasks = [self._fetch_company(c) for c in self.companies]
        return await asyncio.gather(*tasks, return_exceptions=False)

    async def _fetch_company(self, company_cfg: dict) -> ConnectorResult:
        company = company_cfg["company"]
        subdomain = company_cfg["subdomain"]
        url = _WD_SEARCH_URL.format(subdomain=subdomain)
        result = ConnectorResult(connector=self.connector_type, company=company)

        try:
            offset = 0
            while True:
                payload = {**_DEFAULT_PAYLOAD, "offset": offset}
                data: dict = await self._post_json(
                    url, payload,
                    headers={"Content-Type": "application/json"},
                )
                postings = data.get("jobPostings", []) or []
                if not postings:
                    break

                for p in postings:
                    title = p.get("title", "")
                    location = p.get("locationsText", "") or ""
                    external_path = p.get("externalPath", "")
                    job_url = (
                        f"https://{subdomain}.wd1.myworkdayjobs.com/External"
                        + external_path
                        if external_path
                        else ""
                    )
                    posted_on = p.get("postedOn", "")
                    job_id = p.get("bulletFields", [None])[0] or external_path

                    result.jobs.append(JobPosting(
                        company=company,
                        title=title,
                        location=location,
                        url=job_url,
                        posted_date=posted_on[:10] if posted_on else "",
                        employment_type="",
                        job_id=f"wd_{job_id}",
                        connector_type=self.connector_type,
                    ))

                total = data.get("total", 0)
                offset += len(postings)
                if offset >= total:
                    break
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("workday_error", company=company, error=str(exc))

        return result
