"""
core/ats_resolver.py – CareerPageResolver: auto-discovers careers page URL
and detects which ATS a company uses by probing known patterns.
"""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass

import aiohttp
from tenacity import AsyncRetrying, retry_if_exception_type, stop_after_attempt, wait_fixed

from core.logger import get_logger
from storage.models import ATSType

log = get_logger("ats_resolver")

# Ordered probe list: (url_template, ats_type, identifier_extractor_regex_or_None)
_ATS_PROBES = [
    # Greenhouse – boards-api returns JSON
    ("https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", ATSType.GREENHOUSE, None),
    # Lever
    ("https://api.lever.co/v0/postings/{slug}", ATSType.LEVER, None),
    # Ashby
    ("https://api.ashbyhq.com/posting-api/job-board/{slug}", ATSType.ASHBY, None),
    # SmartRecruiters
    ("https://careers.smartrecruiters.com/{slug}", ATSType.SMARTRECRUITERS, None),
    # Jobvite
    ("https://jobs.jobvite.com/{slug}/jobs", ATSType.JOBVITE, None),
]

# HTML pattern → ATS type (checked on careers page HTML)
_HTML_PATTERNS: list[tuple[re.Pattern, ATSType]] = [
    (re.compile(r"greenhouse\.io",         re.I), ATSType.GREENHOUSE),
    (re.compile(r"lever\.co",              re.I), ATSType.LEVER),
    (re.compile(r"ashbyhq\.com",           re.I), ATSType.ASHBY),
    (re.compile(r"myworkdayjobs\.com",     re.I), ATSType.WORKDAY),
    (re.compile(r"smartrecruiters\.com",   re.I), ATSType.SMARTRECRUITERS),
    (re.compile(r"icims\.com",             re.I), ATSType.ICIMS),
    (re.compile(r"taleo\.net",             re.I), ATSType.TALEO),
    (re.compile(r"jobvite\.com",           re.I), ATSType.JOBVITE),
]

# Common careers page path suffixes to try
_CAREERS_PATHS = ["/careers", "/jobs", "/careers/", "/jobs/", "/work-with-us", "/join-us"]


@dataclass
class ResolvedATS:
    ats_type: ATSType
    ats_identifier: str   # board token / slug usable by connectors
    careers_url: str


class CareerPageResolver:
    def __init__(self, session: aiohttp.ClientSession, timeout: int = 15):
        self.session = session
        self.timeout = aiohttp.ClientTimeout(total=timeout)

    async def resolve(self, company_name: str, website: str, slug: str) -> ResolvedATS:
        """
        Try to identify ATS for a company.
        Priority: known slug probes → HTML scrape of careers page.
        """
        # 1. Direct slug probes against known ATS APIs
        result = await self._probe_known_ats(slug)
        if result:
            log.info("ats_resolved_via_probe", company=company_name, ats=result.ats_type)
            return result

        # 2. Find careers page and look for ATS fingerprints in HTML
        careers_url = await self._discover_careers_url(website)
        if careers_url:
            result = await self._detect_ats_from_html(careers_url, slug)
            if result:
                log.info("ats_resolved_via_html", company=company_name, ats=result.ats_type, url=careers_url)
                return result

        log.warning("ats_unresolved", company=company_name)
        return ResolvedATS(
            ats_type=ATSType.PLAYWRIGHT,
            ats_identifier="",
            careers_url=careers_url or f"https://{website}/careers",
        )

    async def _probe_known_ats(self, slug: str) -> ResolvedATS | None:
        tasks = [self._try_probe(slug, url_tmpl, ats) for url_tmpl, ats, _ in _ATS_PROBES]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for r in results:
            if isinstance(r, ResolvedATS):
                return r
        return None

    async def _try_probe(self, slug: str, url_tmpl: str, ats: ATSType) -> ResolvedATS | None:
        url = url_tmpl.format(slug=slug)
        try:
            async with self.session.get(url, timeout=self.timeout, allow_redirects=True) as resp:
                if resp.status == 200:
                    return ResolvedATS(ats_type=ats, ats_identifier=slug, careers_url=url)
        except Exception:
            pass
        return None

    async def _discover_careers_url(self, website: str) -> str | None:
        if not website:
            return None
        base = website.rstrip("/")
        if not base.startswith("http"):
            base = f"https://{base}"
        for path in _CAREERS_PATHS:
            url = base + path
            try:
                async with self.session.get(
                    url, timeout=self.timeout, allow_redirects=True
                ) as resp:
                    if resp.status == 200:
                        return str(resp.url)
            except Exception:
                continue
        return None

    async def _detect_ats_from_html(self, url: str, slug: str) -> ResolvedATS | None:
        try:
            async with self.session.get(url, timeout=self.timeout) as resp:
                if resp.status != 200:
                    return None
                html = await resp.text(errors="ignore")
                for pattern, ats_type in _HTML_PATTERNS:
                    if pattern.search(html):
                        # Try to extract identifier from redirect / iframe URLs
                        identifier = _extract_identifier(html, ats_type) or slug
                        return ResolvedATS(
                            ats_type=ats_type,
                            ats_identifier=identifier,
                            careers_url=url,
                        )
        except Exception:
            pass
        return None


def _extract_identifier(html: str, ats: ATSType) -> str:
    """Best-effort extraction of board token / slug from HTML."""
    patterns = {
        ATSType.GREENHOUSE: re.compile(r"boards\.greenhouse\.io/([a-zA-Z0-9_-]+)", re.I),
        ATSType.LEVER:      re.compile(r"jobs\.lever\.co/([a-zA-Z0-9_-]+)", re.I),
        ATSType.ASHBY:      re.compile(r"jobs\.ashbyhq\.com/([a-zA-Z0-9_-]+)", re.I),
        ATSType.WORKDAY:    re.compile(r"([a-zA-Z0-9_-]+)\.wd\d\.myworkdayjobs\.com", re.I),
    }
    pat = patterns.get(ats)
    if pat:
        m = pat.search(html)
        if m:
            return m.group(1)
    return ""
