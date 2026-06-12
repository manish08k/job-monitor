"""
connectors/supplemental.py – Free supplemental job APIs.
Covers: Adzuna, The Muse, Jooble.
"""

from __future__ import annotations

import asyncio

import aiohttp

from connectors.base import BaseConnector, ConnectorResult, JobPosting
from core.config import Config

ROLE_QUERY = (
    "software engineer OR machine learning engineer OR AI engineer OR "
    "data scientist OR intern OR new grad OR quantitative researcher"
)


class AdzunaConnector(BaseConnector):
    """Adzuna free-tier API – https://developer.adzuna.com/"""
    connector_type = "adzuna"
    BASE_URL = "https://api.adzuna.com/v1/api/jobs/{country}/search/1"

    def __init__(self, session: aiohttp.ClientSession, config: Config):
        super().__init__(session)
        cfg = config.supplemental_apis.get("adzuna", {})
        self.app_id = cfg.get("app_id", "")
        self.api_key = cfg.get("api_key", "")
        self.countries = cfg.get("countries", ["us"])
        self.enabled = cfg.get("enabled", True) and bool(self.app_id) and bool(self.api_key)

    async def fetch_jobs(self) -> list[ConnectorResult]:
        if not self.enabled:
            return []
        tasks = [self._fetch_country(c) for c in self.countries]
        return await asyncio.gather(*tasks, return_exceptions=False)

    async def _fetch_country(self, country: str) -> ConnectorResult:
        result = ConnectorResult(connector=self.connector_type, company=f"Adzuna/{country.upper()}")
        url = self.BASE_URL.format(country=country)
        params = {
            "app_id": self.app_id,
            "app_key": self.api_key,
            "what": ROLE_QUERY,
            "results_per_page": 50,
            "content-type": "application/json",
        }
        try:
            data = await self._get_json(url, params=params)
            for job in data.get("results", []):
                title = job.get("title", "")
                location = job.get("location", {}).get("display_name", "")
                url_apply = job.get("redirect_url", "")
                job_id = job.get("id", "")
                created = job.get("created", "")
                company_name = job.get("company", {}).get("display_name", "")
                result.jobs.append(JobPosting(
                    company=company_name or f"Adzuna/{country.upper()}",
                    title=title,
                    location=location,
                    url=url_apply,
                    posted_date=created[:10] if created else "",
                    job_id=f"adz_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("adzuna_error", country=country, error=str(exc))
        return result


class TheMuseConnector(BaseConnector):
    """The Muse public API – no auth required for basic queries."""
    connector_type = "the_muse"
    BASE_URL = "https://www.themuse.com/api/public/jobs"

    def __init__(self, session: aiohttp.ClientSession, config: Config):
        super().__init__(session)
        cfg = config.supplemental_apis.get("the_muse", {})
        self.api_key = cfg.get("api_key", "")
        self.enabled = cfg.get("enabled", True)

    async def fetch_jobs(self) -> list[ConnectorResult]:
        if not self.enabled:
            return []
        result = ConnectorResult(connector=self.connector_type, company="The Muse")
        categories = [
            "Software Engineer", "Data Science", "Machine Learning",
            "Internship", "Engineering",
        ]
        try:
            for cat in categories:
                params: dict = {"category": cat, "page": 1, "descending": "true"}
                if self.api_key:
                    params["api_key"] = self.api_key
                data = await self._get_json(self.BASE_URL, params=params)
                for job in data.get("results", []):
                    title = job.get("name", "")
                    locations = job.get("locations", []) or []
                    loc_str = ", ".join(l.get("name", "") for l in locations if isinstance(l, dict))
                    company_info = job.get("company", {}) or {}
                    company_name = company_info.get("name", "")
                    job_url = job.get("refs", {}).get("landing_page", "")
                    job_id = str(job.get("id", ""))
                    published = job.get("publication_date", "")
                    result.jobs.append(JobPosting(
                        company=company_name,
                        title=title,
                        location=loc_str,
                        url=job_url,
                        posted_date=published[:10] if published else "",
                        job_id=f"muse_{job_id}",
                        connector_type=self.connector_type,
                    ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("the_muse_error", error=str(exc))
        return [result]


class JoobleConnector(BaseConnector):
    """Jooble API – requires API key, free tier available."""
    connector_type = "jooble"
    BASE_URL = "https://jooble.org/api/{api_key}"

    def __init__(self, session: aiohttp.ClientSession, config: Config):
        super().__init__(session)
        cfg = config.supplemental_apis.get("jooble", {})
        self.api_key = cfg.get("api_key", "")
        self.enabled = cfg.get("enabled", True) and bool(self.api_key)

    async def fetch_jobs(self) -> list[ConnectorResult]:
        if not self.enabled:
            return []
        result = ConnectorResult(connector=self.connector_type, company="Jooble")
        url = self.BASE_URL.format(api_key=self.api_key)
        queries = [
            "software engineer",
            "machine learning engineer",
            "AI engineer intern",
            "quantitative researcher",
        ]
        try:
            for q in queries:
                payload = {"keywords": q, "location": "", "page": 1}
                data = await self._post_json(url, payload)
                for job in data.get("jobs", []):
                    title = job.get("title", "")
                    location = job.get("location", "")
                    job_url = job.get("link", "")
                    company_name = job.get("company", "")
                    updated = job.get("updated", "")
                    job_id = job.get("id", "")
                    result.jobs.append(JobPosting(
                        company=company_name,
                        title=title,
                        location=location,
                        url=job_url,
                        posted_date=updated[:10] if updated else "",
                        job_id=f"jooble_{job_id}",
                        connector_type=self.connector_type,
                    ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("jooble_error", error=str(exc))
        return [result]
