"""
connectors/greenhouse.py – Greenhouse public board API connector.
Endpoint: https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs
"""

from __future__ import annotations

import asyncio
from typing import Any

import aiohttp

from connectors.base import BaseConnector, ConnectorResult, JobPosting
from core.config import Config


class GreenhouseConnector(BaseConnector):
    connector_type = "greenhouse"
    BASE_URL = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs"

    def __init__(self, session: aiohttp.ClientSession, config: Config):
        super().__init__(session)
        self.companies = config.greenhouse_companies
        self.role_filters = config.role_filters
        self.location_filters = config.location_filters

    async def fetch_jobs(self) -> list[ConnectorResult]:
        tasks = [self._fetch_company(c) for c in self.companies]
        return await asyncio.gather(*tasks, return_exceptions=False)

    async def _fetch_company(self, company_cfg: dict) -> ConnectorResult:
        company = company_cfg["company"]
        token = company_cfg["board_token"]
        url = self.BASE_URL.format(token=token)
        result = ConnectorResult(connector=self.connector_type, company=company)

        try:
            data: dict = await self._get_json(url, params={"content": "true"})
            postings: list[dict] = data.get("jobs", [])
            for p in postings:
                title = p.get("title", "")
                location_info = p.get("location", {}) or {}
                location = location_info.get("name", "")
                job_url = p.get("absolute_url", "") or p.get("url", "")
                job_id = str(p.get("id", ""))
                updated_at = p.get("updated_at", "")

                result.jobs.append(JobPosting(
                    company=company,
                    title=title,
                    location=location,
                    url=job_url,
                    posted_date=updated_at[:10] if updated_at else "",
                    employment_type=self._infer_employment_type(p),
                    job_id=f"gh_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("greenhouse_error", company=company, error=str(exc))

        return result

    @staticmethod
    def _infer_employment_type(posting: dict) -> str:
        metadata = posting.get("metadata", []) or []
        for m in metadata:
            if isinstance(m, dict) and m.get("name", "").lower() == "employment type":
                return str(m.get("value", ""))
        return ""
