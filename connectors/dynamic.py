"""
connectors/dynamic.py – DynamicConnector: routes any Company record
to the correct connector based on its detected ATSType.
This replaces all hardcoded company-specific connector classes.
"""

from __future__ import annotations

from datetime import datetime

import aiohttp

from connectors.base import ConnectorResult, JobPosting
from core.logger import get_logger
from storage.models import ATSType, Company

log = get_logger("connector.dynamic")


class DynamicConnector:
    """
    Given a Company ORM object, calls the right ATS endpoint.
    All existing per-company connectors are superseded by this class.
    """

    connector_type = "dynamic"

    def __init__(self, session: aiohttp.ClientSession, timeout: int = 30):
        self.session = session
        self.timeout = aiohttp.ClientTimeout(total=timeout)

    async def fetch(self, company: Company) -> ConnectorResult:
        result = ConnectorResult(
            connector=str(company.ats_type),
            company=company.name,
        )
        try:
            ats = company.ats_type
            ident = company.ats_identifier or ""

            if ats == ATSType.GREENHOUSE:
                result.jobs = await self._greenhouse(company.name, ident)
            elif ats == ATSType.LEVER:
                result.jobs = await self._lever(company.name, ident)
            elif ats == ATSType.ASHBY:
                result.jobs = await self._ashby(company.name, ident)
            elif ats == ATSType.WORKDAY:
                result.jobs = await self._workday(company.name, ident)
            elif ats == ATSType.SMARTRECRUITERS:
                result.jobs = await self._smartrecruiters(company.name, ident)
            elif ats == ATSType.DIRECT_API:
                result.jobs = await self._direct_api(company)
            elif ats in (ATSType.UNKNOWN, ATSType.PLAYWRIGHT):
                result.error = f"ATS not resolved for {company.name}"
            else:
                result.error = f"No connector for ATS type: {ats}"
        except Exception as exc:
            result.error = str(exc)
            log.warning("dynamic_connector_error", company=company.name, error=str(exc))
        return result

    # ── Greenhouse ────────────────────────────────────────────
    async def _greenhouse(self, company: str, token: str) -> list[JobPosting]:
        url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs"
        data = await self._get_json(url, params={"content": "true"})
        jobs = []
        for p in data.get("jobs", []):
            jobs.append(JobPosting(
                company=company,
                title=p.get("title", ""),
                location=(p.get("location") or {}).get("name", ""),
                url=p.get("absolute_url", ""),
                posted_date=(p.get("updated_at") or "")[:10],
                job_id=f"gh_{p.get('id','')}",
                connector_type="greenhouse",
            ))
        return jobs

    # ── Lever ─────────────────────────────────────────────────
    async def _lever(self, company: str, slug: str) -> list[JobPosting]:
        url = f"https://api.lever.co/v0/postings/{slug}"
        postings = await self._get_json(url)
        if not isinstance(postings, list):
            postings = []
        jobs = []
        for p in postings:
            cats = p.get("categories", {}) or {}
            created = p.get("createdAt", 0)
            posted = ""
            if created:
                posted = datetime.utcfromtimestamp(created / 1000).strftime("%Y-%m-%d")
            jobs.append(JobPosting(
                company=company,
                title=p.get("text", ""),
                location=cats.get("location", ""),
                url=p.get("hostedUrl", ""),
                posted_date=posted,
                employment_type=cats.get("commitment", ""),
                job_id=f"lv_{p.get('id','')}",
                connector_type="lever",
            ))
        return jobs

    # ── Ashby ─────────────────────────────────────────────────
    async def _ashby(self, company: str, subdomain: str) -> list[JobPosting]:
        url = f"https://api.ashbyhq.com/posting-api/job-board/{subdomain}"
        data = await self._get_json(url)
        jobs = []
        for p in data.get("jobs", []):
            loc = p.get("locationName") or (p.get("location") or {}).get("name", "")
            pub = p.get("publishedDate") or p.get("createdAt", "")
            jobs.append(JobPosting(
                company=company,
                title=p.get("title", ""),
                location=str(loc),
                url=p.get("jobUrl") or p.get("applyUrl", ""),
                posted_date=pub[:10] if pub else "",
                employment_type=p.get("employmentType", ""),
                job_id=f"ash_{p.get('id','')}",
                connector_type="ashby",
            ))
        return jobs

    # ── Workday ───────────────────────────────────────────────
    async def _workday(self, company: str, subdomain: str) -> list[JobPosting]:
        url = (
            f"https://{subdomain}.wd1.myworkdayjobs.com/wday/cxs/{subdomain}/External/jobs"
        )
        jobs = []
        offset = 0
        while True:
            data = await self._post_json(url, {"appliedFacets": {}, "limit": 100, "offset": offset, "searchText": ""})
            postings = data.get("jobPostings", [])
            if not postings:
                break
            for p in postings:
                ext_path = p.get("externalPath", "")
                job_url = f"https://{subdomain}.wd1.myworkdayjobs.com/External{ext_path}" if ext_path else ""
                posted = p.get("postedOn", "")
                jobs.append(JobPosting(
                    company=company,
                    title=p.get("title", ""),
                    location=p.get("locationsText", ""),
                    url=job_url,
                    posted_date=posted[:10] if posted else "",
                    job_id=f"wd_{ext_path}",
                    connector_type="workday",
                ))
            offset += len(postings)
            if offset >= data.get("total", 0):
                break
        return jobs

    # ── SmartRecruiters ───────────────────────────────────────
    async def _smartrecruiters(self, company: str, slug: str) -> list[JobPosting]:
        url = f"https://api.smartrecruiters.com/v1/companies/{slug}/postings"
        data = await self._get_json(url, params={"limit": 100, "offset": 0})
        jobs = []
        for p in data.get("content", []):
            loc = p.get("location", {}) or {}
            location = f"{loc.get('city','')}, {loc.get('country','')}".strip(", ")
            job_id = p.get("id", "")
            jobs.append(JobPosting(
                company=company,
                title=p.get("name", ""),
                location=location,
                url=f"https://jobs.smartrecruiters.com/{slug}/{job_id}",
                posted_date=(p.get("releasedDate") or "")[:10],
                employment_type=p.get("typeOfEmployment", {}).get("label", ""),
                job_id=f"sr_{job_id}",
                connector_type="smartrecruiters",
            ))
        return jobs

    # ── Direct API (FAANG + special cases) ───────────────────
    async def _direct_api(self, company: Company) -> list[JobPosting]:
        name_lower = company.name.lower()
        if "google" in name_lower:
            return await self._google()
        if "microsoft" in name_lower:
            return await self._microsoft()
        if "amazon" in name_lower:
            return await self._amazon()
        if "meta" in name_lower:
            return await self._meta()
        if "apple" in name_lower:
            return await self._apple()
        if "jane street" in name_lower:
            return await self._jane_street()
        if "linkedin" in name_lower:
            return await self._linkedin()
        log.warning("no_direct_api_impl", company=company.name)
        return []

    async def _google(self) -> list[JobPosting]:
        url = "https://careers.google.com/api/jobs/jobs-v1/search/"
        params = {"q": "software engineer OR machine learning OR AI OR intern", "hl": "en_US", "page_size": 100}
        data = await self._get_json(url, params=params)
        jobs = []
        for j in data.get("jobs", []):
            locs = j.get("locations", [{}])
            loc = ", ".join(l.get("display", "") for l in locs if isinstance(l, dict))
            jid = j.get("job_id", "")
            jobs.append(JobPosting(
                company="Google", title=j.get("job_title", ""),
                location=loc, url=f"https://careers.google.com/jobs/results/{jid}",
                posted_date=(j.get("publish_date") or "")[:10],
                job_id=f"goog_{jid}", connector_type="direct_api",
            ))
        return jobs

    async def _microsoft(self) -> list[JobPosting]:
        url = "https://gcsservices.careers.microsoft.com/search/api/v1/search"
        data = await self._get_json(url, params={"q": "engineer", "l": "en_us", "pg": 1, "pgSz": 100, "o": "Relevance"})
        jobs = []
        for op in data.get("operationResult", {}).get("result", {}).get("jobs", []):
            props = op.get("properties", {}) or {}
            locs = props.get("locations", [])
            loc = ", ".join(locs) if isinstance(locs, list) else ""
            jid = op.get("jobId", "")
            jobs.append(JobPosting(
                company="Microsoft", title=op.get("title", ""),
                location=loc, url=f"https://jobs.careers.microsoft.com/global/en/job/{jid}",
                posted_date=(props.get("postingDate") or "")[:10],
                job_id=f"ms_{jid}", connector_type="direct_api",
            ))
        return jobs

    async def _amazon(self) -> list[JobPosting]:
        url = "https://www.amazon.jobs/en/search.json"
        data = await self._get_json(url, params={"query": "software engineer machine learning", "result_limit": 100})
        jobs = []
        for j in data.get("jobs", []):
            path = j.get("job_path", "")
            jid = j.get("id_icims", "") or j.get("job_id", "")
            jobs.append(JobPosting(
                company="Amazon", title=j.get("title", ""),
                location=j.get("location", ""),
                url=f"https://www.amazon.jobs{path}" if path else "",
                posted_date=j.get("posted_date", ""),
                employment_type=j.get("employment_type", ""),
                job_id=f"amz_{jid}", connector_type="direct_api",
            ))
        return jobs

    async def _meta(self) -> list[JobPosting]:
        url = "https://www.metacareers.com/jobs/search/"
        data = await self._get_json(url, params={"q": "engineer", "page": 1, "results_per_page": 100})
        jobs = []
        for j in data.get("data", []):
            locs = j.get("locations", []) or []
            loc = ", ".join(l.get("city", "") for l in locs if isinstance(l, dict))
            jid = str(j.get("id", ""))
            jobs.append(JobPosting(
                company="Meta", title=j.get("title", ""),
                location=loc, url=f"https://www.metacareers.com/jobs/{jid}/",
                job_id=f"meta_{jid}", connector_type="direct_api",
            ))
        return jobs

    async def _apple(self) -> list[JobPosting]:
        url = "https://jobs.apple.com/api/role/search"
        data = await self._post_json(url, {"query": "software engineer", "locale": "en-us", "page": 1, "pageSize": 100})
        jobs = []
        for j in data.get("searchResults", []):
            locs = j.get("locations", []) or []
            loc = ", ".join(l.get("name", "") for l in locs if isinstance(l, dict))
            jid = j.get("positionId", "") or j.get("id", "")
            jobs.append(JobPosting(
                company="Apple", title=j.get("postingTitle", "") or j.get("title", ""),
                location=loc, url=f"https://jobs.apple.com/en-us/details/{jid}",
                posted_date=(j.get("postDateInGMT") or "")[:10],
                job_id=f"aapl_{jid}", connector_type="direct_api",
            ))
        return jobs

    async def _jane_street(self) -> list[JobPosting]:
        url = "https://www.janestreet.com/join-jane-street/open-roles/json/"
        data = await self._get_json(url)
        roles = data if isinstance(data, list) else data.get("roles", data.get("jobs", []))
        jobs = []
        for p in roles:
            title = p.get("name") or p.get("title", "")
            slug = p.get("slug") or p.get("id", "")
            jobs.append(JobPosting(
                company="Jane Street", title=title,
                location=str(p.get("location", p.get("office", ""))),
                url=f"https://www.janestreet.com/join-jane-street/position/{slug}/" if slug else "https://www.janestreet.com/join-jane-street/open-roles/",
                job_id=f"js_{slug}", connector_type="direct_api",
            ))
        return jobs

    async def _linkedin(self) -> list[JobPosting]:
        # LinkedIn Jobs API requires auth; return empty and fall back to manual
        return []

    # ── HTTP helpers ──────────────────────────────────────────
    async def _get_json(self, url: str, **kwargs):
        async with self.session.get(url, timeout=self.timeout, **kwargs) as resp:
            resp.raise_for_status()
            return await resp.json(content_type=None)

    async def _post_json(self, url: str, payload: dict, **kwargs):
        async with self.session.post(url, json=payload, timeout=self.timeout, **kwargs) as resp:
            resp.raise_for_status()
            return await resp.json(content_type=None)
