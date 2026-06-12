"""
connectors/quant.py – Connectors for quant trading firms.
Jane Street, Citadel, HRT, Two Sigma, Jump Trading, Optiver, IMC, DRW.
"""

from __future__ import annotations

import aiohttp

from connectors.base import BaseConnector, ConnectorResult, JobPosting


class JaneStreetConnector(BaseConnector):
    connector_type = "jane_street"
    URL = "https://www.janestreet.com/join-jane-street/open-roles/json/"

    async def fetch_jobs(self) -> list[ConnectorResult]:
        result = ConnectorResult(connector=self.connector_type, company="Jane Street")
        try:
            data = await self._get_json(self.URL)
            roles = data if isinstance(data, list) else data.get("roles", data.get("jobs", []))
            for p in roles:
                title = p.get("name") or p.get("title", "")
                location = p.get("location", "") or p.get("office", "")
                slug = p.get("slug") or p.get("id", "")
                url = (
                    f"https://www.janestreet.com/join-jane-street/position/{slug}/"
                    if slug else "https://www.janestreet.com/join-jane-street/open-roles/"
                )
                result.jobs.append(JobPosting(
                    company="Jane Street",
                    title=title,
                    location=str(location),
                    url=url,
                    job_id=f"js_{slug}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("jane_street_error", error=str(exc))
        return [result]


class CitadelConnector(BaseConnector):
    """Citadel uses Greenhouse."""
    connector_type = "citadel"
    URL = "https://boards-api.greenhouse.io/v1/boards/citadel/jobs"

    async def fetch_jobs(self) -> list[ConnectorResult]:
        result = ConnectorResult(connector=self.connector_type, company="Citadel")
        try:
            data = await self._get_json(self.URL)
            for p in data.get("jobs", []):
                title = p.get("title", "")
                loc = (p.get("location") or {}).get("name", "")
                url = p.get("absolute_url", "")
                job_id = str(p.get("id", ""))
                result.jobs.append(JobPosting(
                    company="Citadel",
                    title=title,
                    location=loc,
                    url=url,
                    job_id=f"cit_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("citadel_error", error=str(exc))
        return [result]


class HRTConnector(BaseConnector):
    """Hudson River Trading – public Greenhouse board."""
    connector_type = "hrt"
    URL = "https://boards-api.greenhouse.io/v1/boards/hudsonrivertrading/jobs"

    async def fetch_jobs(self) -> list[ConnectorResult]:
        result = ConnectorResult(connector=self.connector_type, company="Hudson River Trading")
        try:
            data = await self._get_json(self.URL)
            for p in data.get("jobs", []):
                title = p.get("title", "")
                loc = (p.get("location") or {}).get("name", "")
                url = p.get("absolute_url", "")
                job_id = str(p.get("id", ""))
                result.jobs.append(JobPosting(
                    company="Hudson River Trading",
                    title=title,
                    location=loc,
                    url=url,
                    job_id=f"hrt_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("hrt_error", error=str(exc))
        return [result]


class TwoSigmaConnector(BaseConnector):
    """Two Sigma – public Greenhouse board."""
    connector_type = "two_sigma"
    URL = "https://boards-api.greenhouse.io/v1/boards/twosigma/jobs"

    async def fetch_jobs(self) -> list[ConnectorResult]:
        result = ConnectorResult(connector=self.connector_type, company="Two Sigma")
        try:
            data = await self._get_json(self.URL)
            for p in data.get("jobs", []):
                title = p.get("title", "")
                loc = (p.get("location") or {}).get("name", "")
                url = p.get("absolute_url", "")
                job_id = str(p.get("id", ""))
                result.jobs.append(JobPosting(
                    company="Two Sigma",
                    title=title,
                    location=loc,
                    url=url,
                    job_id=f"ts_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("two_sigma_error", error=str(exc))
        return [result]


class JumpTradingConnector(BaseConnector):
    """Jump Trading – public Lever board."""
    connector_type = "jump_trading"
    URL = "https://api.lever.co/v0/postings/jumptrading"

    async def fetch_jobs(self) -> list[ConnectorResult]:
        result = ConnectorResult(connector=self.connector_type, company="Jump Trading")
        try:
            postings = await self._get_json(self.URL)
            if not isinstance(postings, list):
                postings = []
            for p in postings:
                title = p.get("text", "")
                cats = p.get("categories", {}) or {}
                location = cats.get("location", "")
                url = p.get("hostedUrl", "")
                job_id = p.get("id", "")
                from datetime import datetime
                created = p.get("createdAt", 0)
                posted = datetime.utcfromtimestamp(created / 1000).strftime("%Y-%m-%d") if created else ""
                result.jobs.append(JobPosting(
                    company="Jump Trading",
                    title=title,
                    location=location,
                    url=url,
                    posted_date=posted,
                    job_id=f"jt_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("jump_trading_error", error=str(exc))
        return [result]


class OptiverConnector(BaseConnector):
    """Optiver – Greenhouse board."""
    connector_type = "optiver"
    URL = "https://boards-api.greenhouse.io/v1/boards/optiver/jobs"

    async def fetch_jobs(self) -> list[ConnectorResult]:
        result = ConnectorResult(connector=self.connector_type, company="Optiver")
        try:
            data = await self._get_json(self.URL)
            for p in data.get("jobs", []):
                title = p.get("title", "")
                loc = (p.get("location") or {}).get("name", "")
                url = p.get("absolute_url", "")
                job_id = str(p.get("id", ""))
                result.jobs.append(JobPosting(
                    company="Optiver",
                    title=title,
                    location=loc,
                    url=url,
                    job_id=f"opt_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("optiver_error", error=str(exc))
        return [result]


class IMCConnector(BaseConnector):
    """IMC Trading – Greenhouse board."""
    connector_type = "imc"
    URL = "https://boards-api.greenhouse.io/v1/boards/imc/jobs"

    async def fetch_jobs(self) -> list[ConnectorResult]:
        result = ConnectorResult(connector=self.connector_type, company="IMC Trading")
        try:
            data = await self._get_json(self.URL)
            for p in data.get("jobs", []):
                title = p.get("title", "")
                loc = (p.get("location") or {}).get("name", "")
                url = p.get("absolute_url", "")
                job_id = str(p.get("id", ""))
                result.jobs.append(JobPosting(
                    company="IMC Trading",
                    title=title,
                    location=loc,
                    url=url,
                    job_id=f"imc_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("imc_error", error=str(exc))
        return [result]


class DRWConnector(BaseConnector):
    """DRW – Greenhouse board."""
    connector_type = "drw"
    URL = "https://boards-api.greenhouse.io/v1/boards/drw/jobs"

    async def fetch_jobs(self) -> list[ConnectorResult]:
        result = ConnectorResult(connector=self.connector_type, company="DRW")
        try:
            data = await self._get_json(self.URL)
            for p in data.get("jobs", []):
                title = p.get("title", "")
                loc = (p.get("location") or {}).get("name", "")
                url = p.get("absolute_url", "")
                job_id = str(p.get("id", ""))
                result.jobs.append(JobPosting(
                    company="DRW",
                    title=title,
                    location=loc,
                    url=url,
                    job_id=f"drw_{job_id}",
                    connector_type=self.connector_type,
                ))
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("drw_error", error=str(exc))
        return [result]
