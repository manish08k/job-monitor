"""
connectors/direct.py – Direct API connectors for major tech companies.
Covers: Google, Microsoft, Amazon, Meta, Apple, NVIDIA, OpenAI, Anthropic, Databricks.
"""

from __future__ import annotations

import asyncio
import json

import aiohttp

from connectors.base import BaseConnector, ConnectorResult, JobPosting


class GoogleConnector(BaseConnector):
    connector_type = "google"
    # Google uses a public JSON API for careers
    SEARCH_URL = "https://careers.google.com/api/jobs/jobs-v1/search/"

    async def fetch_jobs(self) -> list[ConnectorResult]:
        result = ConnectorResult(connector=self.connector_type, company="Google")
        params = {
            "q": "software engineer OR machine learning OR AI OR data scientist OR intern",
            "location.region": "US",
            "hl": "en_US",
            "page_size": 100,
        }
        try:
            data = await self._get_json(self.SEARCH_URL, params=params)
            for job in data.get("jobs", []):
                title = job.get("job_title", "")
                locations = job.get("locations", [{}])
                loc_str = ", ".join(
                    l.get("display", "") for l in locations if isinstance(l, dict)
                )
                job_id = job.get("job_id", "")
                url = f"https://careers.google.com/jobs/results/{job_id}"
                posted = job.get("publish_date", "")
                result.jobs.append(JobPosting(
                    company="Google",
                    title=title,
                    location=loc_str,
                    url=url,
                    posted_date=posted[:10] if posted else "",
                    job_id=f"goog_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("google_error", error=str(exc))
        return [result]


class MicrosoftConnector(BaseConnector):
    connector_type = "microsoft"
    SEARCH_URL = "https://gcsservices.careers.microsoft.com/search/api/v1/search"

    async def fetch_jobs(self) -> list[ConnectorResult]:
        result = ConnectorResult(connector=self.connector_type, company="Microsoft")
        params = {
            "q": "software engineer",
            "l": "en_us",
            "pg": 1,
            "pgSz": 100,
            "o": "Relevance",
        }
        try:
            data = await self._get_json(self.SEARCH_URL, params=params)
            for op in data.get("operationResult", {}).get("result", {}).get("jobs", []):
                title = op.get("title", "")
                locations = op.get("properties", {}).get("locations", [])
                loc_str = ", ".join(locations) if isinstance(locations, list) else ""
                job_id = op.get("jobId", "")
                url = f"https://jobs.careers.microsoft.com/global/en/job/{job_id}"
                posted = op.get("properties", {}).get("postingDate", "")
                result.jobs.append(JobPosting(
                    company="Microsoft",
                    title=title,
                    location=loc_str,
                    url=url,
                    posted_date=posted[:10] if posted else "",
                    job_id=f"ms_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("microsoft_error", error=str(exc))
        return [result]


class AmazonConnector(BaseConnector):
    connector_type = "amazon"
    SEARCH_URL = "https://www.amazon.jobs/en/search.json"

    async def fetch_jobs(self) -> list[ConnectorResult]:
        result = ConnectorResult(connector=self.connector_type, company="Amazon")
        params = {
            "query": "software development engineer machine learning",
            "result_limit": 100,
            "offset": 0,
        }
        try:
            data = await self._get_json(self.SEARCH_URL, params=params)
            for job in data.get("jobs", []):
                title = job.get("title", "")
                location = job.get("location", "")
                job_path = job.get("job_path", "")
                url = f"https://www.amazon.jobs{job_path}" if job_path else ""
                job_id = job.get("id_icims", "") or job.get("job_id", "")
                posted = job.get("posted_date", "")
                result.jobs.append(JobPosting(
                    company="Amazon",
                    title=title,
                    location=location,
                    url=url,
                    posted_date=posted,
                    employment_type=job.get("employment_type", ""),
                    job_id=f"amz_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("amazon_error", error=str(exc))
        return [result]


class MetaConnector(BaseConnector):
    connector_type = "meta"
    SEARCH_URL = "https://www.metacareers.com/jobs/search/"

    async def fetch_jobs(self) -> list[ConnectorResult]:
        result = ConnectorResult(connector=self.connector_type, company="Meta")
        params = {
            "q": "software engineer machine learning",
            "page": 1,
            "results_per_page": 100,
            "is_leadership": False,
            "is_for_experienced_professionals": False,
        }
        try:
            data = await self._get_json(self.SEARCH_URL, params=params)
            for job in data.get("data", []):
                title = job.get("title", "")
                locations = job.get("locations", [])
                loc_str = ", ".join(l.get("city", "") for l in locations if isinstance(l, dict))
                job_id = str(job.get("id", ""))
                url = f"https://www.metacareers.com/jobs/{job_id}/"
                result.jobs.append(JobPosting(
                    company="Meta",
                    title=title,
                    location=loc_str,
                    url=url,
                    job_id=f"meta_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("meta_error", error=str(exc))
        return [result]


class AppleConnector(BaseConnector):
    """Apple Careers – uses their public search API."""
    connector_type = "apple"
    SEARCH_URL = "https://jobs.apple.com/api/role/search"

    async def fetch_jobs(self) -> list[ConnectorResult]:
        result = ConnectorResult(connector=self.connector_type, company="Apple")
        payload = {
            "query": "software engineer machine learning",
            "locale": "en-us",
            "page": 1,
            "pageSize": 100,
        }
        try:
            data = await self._post_json(self.SEARCH_URL, payload)
            for job in data.get("searchResults", []):
                title = job.get("postingTitle", "") or job.get("title", "")
                locations = job.get("locations", []) or []
                loc_str = ", ".join(
                    l.get("name", "") for l in locations if isinstance(l, dict)
                )
                job_id = job.get("positionId", "") or job.get("id", "")
                url = f"https://jobs.apple.com/en-us/details/{job_id}"
                posted = job.get("postDateInGMT", "")
                result.jobs.append(JobPosting(
                    company="Apple",
                    title=title,
                    location=loc_str,
                    url=url,
                    posted_date=posted[:10] if posted else "",
                    job_id=f"aapl_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("apple_error", error=str(exc))
        return [result]


class NvidiaConnector(BaseConnector):
    """NVIDIA Careers – Greenhouse under the hood."""
    connector_type = "nvidia"
    URL = "https://boards-api.greenhouse.io/v1/boards/nvidia/jobs"

    async def fetch_jobs(self) -> list[ConnectorResult]:
        result = ConnectorResult(connector=self.connector_type, company="NVIDIA")
        try:
            data = await self._get_json(self.URL)
            for p in data.get("jobs", []):
                title = p.get("title", "")
                loc = (p.get("location") or {}).get("name", "")
                url = p.get("absolute_url", "")
                job_id = str(p.get("id", ""))
                result.jobs.append(JobPosting(
                    company="NVIDIA",
                    title=title,
                    location=loc,
                    url=url,
                    job_id=f"nv_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("nvidia_error", error=str(exc))
        return [result]


class OpenAIConnector(BaseConnector):
    """OpenAI Careers – Greenhouse board."""
    connector_type = "openai"
    URL = "https://boards-api.greenhouse.io/v1/boards/openai/jobs"

    async def fetch_jobs(self) -> list[ConnectorResult]:
        result = ConnectorResult(connector=self.connector_type, company="OpenAI")
        try:
            data = await self._get_json(self.URL)
            for p in data.get("jobs", []):
                title = p.get("title", "")
                loc = (p.get("location") or {}).get("name", "")
                url = p.get("absolute_url", "")
                job_id = str(p.get("id", ""))
                result.jobs.append(JobPosting(
                    company="OpenAI",
                    title=title,
                    location=loc,
                    url=url,
                    job_id=f"oai_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("openai_error", error=str(exc))
        return [result]


class AnthropicConnector(BaseConnector):
    """Anthropic Careers – Greenhouse board."""
    connector_type = "anthropic"
    URL = "https://boards-api.greenhouse.io/v1/boards/anthropic/jobs"

    async def fetch_jobs(self) -> list[ConnectorResult]:
        result = ConnectorResult(connector=self.connector_type, company="Anthropic")
        try:
            data = await self._get_json(self.URL)
            for p in data.get("jobs", []):
                title = p.get("title", "")
                loc = (p.get("location") or {}).get("name", "")
                url = p.get("absolute_url", "")
                job_id = str(p.get("id", ""))
                result.jobs.append(JobPosting(
                    company="Anthropic",
                    title=title,
                    location=loc,
                    url=url,
                    job_id=f"anth_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("anthropic_error", error=str(exc))
        return [result]


class DatabricksConnector(BaseConnector):
    """Databricks Careers – Greenhouse board."""
    connector_type = "databricks"
    URL = "https://boards-api.greenhouse.io/v1/boards/databricks/jobs"

    async def fetch_jobs(self) -> list[ConnectorResult]:
        result = ConnectorResult(connector=self.connector_type, company="Databricks")
        try:
            data = await self._get_json(self.URL)
            for p in data.get("jobs", []):
                title = p.get("title", "")
                loc = (p.get("location") or {}).get("name", "")
                url = p.get("absolute_url", "")
                job_id = str(p.get("id", ""))
                result.jobs.append(JobPosting(
                    company="Databricks",
                    title=title,
                    location=loc,
                    url=url,
                    job_id=f"db_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("databricks_error", error=str(exc))
        return [result]
