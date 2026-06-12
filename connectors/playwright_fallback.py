"""
connectors/playwright_fallback.py – Browser automation fallback.
Only invoked when all API-based methods fail for a given company.
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from typing import Callable

from connectors.base import ConnectorResult, JobPosting
from core.config import Config
from core.logger import get_logger

logger = get_logger("connector.playwright")

# Registry of company slug → scrape function name
PLAYWRIGHT_REGISTRY: dict[str, str] = {
    "stripe": "_scrape_stripe",
    "cloudflare": "_scrape_cloudflare",
}


@dataclass
class PlaywrightTarget:
    company: str
    url: str
    slug: str


class PlaywrightConnector:
    """
    Uses Playwright (async API) to scrape job pages as a last resort.
    Only runs if config.playwright.enabled = True.
    """
    connector_type = "playwright"

    def __init__(self, config: Config, targets: list[PlaywrightTarget] | None = None):
        self.config = config
        self.targets = targets or []
        self.log = get_logger("connector.playwright")

    async def fetch_jobs(self, company: str, url: str) -> ConnectorResult:
        """Generic Playwright scraper that extracts job-like data from a careers page."""
        result = ConnectorResult(connector=self.connector_type, company=company)
        if not self.config.playwright.enabled:
            result.error = "Playwright disabled in config"
            return result

        try:
            from playwright.async_api import async_playwright
        except ImportError:
            result.error = "playwright not installed"
            return result

        try:
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(
                    headless=self.config.playwright.headless,
                )
                ctx = await browser.new_context(
                    user_agent=self.config.playwright.user_agent,
                )
                page = await ctx.new_page()
                page.set_default_timeout(self.config.playwright.timeout_ms)

                self.log.info("playwright_navigate", company=company, url=url)
                await page.goto(url, wait_until="networkidle")

                # Try to intercept JSON API calls first (most modern SPAs)
                jobs = await self._extract_from_page(page, company, url)
                result.jobs = jobs
                await browser.close()
        except Exception as exc:
            result.error = str(exc)
            self.log.warning("playwright_error", company=company, error=str(exc))
        return result

    async def _extract_from_page(self, page, company: str, url: str) -> list[JobPosting]:
        """Extract job postings from page DOM using common patterns."""
        jobs: list[JobPosting] = []

        # Strategy 1: Look for JSON-LD structured data
        json_ld = await page.evaluate("""() => {
            const scripts = Array.from(document.querySelectorAll('script[type="application/ld+json"]'));
            return scripts.map(s => { try { return JSON.parse(s.textContent); } catch { return null; } })
                          .filter(Boolean);
        }""")
        for schema in json_ld:
            if isinstance(schema, list):
                schema = schema[0] if schema else {}
            if schema.get("@type") == "JobPosting":
                title = schema.get("title", "")
                location = _extract_ld_location(schema)
                apply_url = schema.get("url") or url
                job_id = schema.get("identifier", {}).get("value", "") if isinstance(schema.get("identifier"), dict) else ""
                date_posted = schema.get("datePosted", "")
                jobs.append(JobPosting(
                    company=company,
                    title=title,
                    location=location,
                    url=apply_url,
                    posted_date=date_posted[:10] if date_posted else "",
                    job_id=f"pw_{job_id}" if job_id else "",
                    connector_type=self.connector_type,
                ))

        if jobs:
            return jobs

        # Strategy 2: Look for common job listing link patterns
        links = await page.evaluate("""() => {
            const anchors = Array.from(document.querySelectorAll('a[href]'));
            return anchors
                .filter(a => /job|career|role|position|opening/i.test(a.href + a.textContent))
                .map(a => ({ text: a.innerText.trim(), href: a.href }))
                .filter(x => x.text.length > 5 && x.text.length < 200);
        }""")

        seen: set[str] = set()
        for link in links[:100]:
            title = link.get("text", "").strip()
            href = link.get("href", "")
            if not title or href in seen:
                continue
            seen.add(href)
            jobs.append(JobPosting(
                company=company,
                title=title,
                location="",
                url=href,
                connector_type=self.connector_type,
            ))

        return jobs


def _extract_ld_location(schema: dict) -> str:
    loc = schema.get("jobLocation")
    if not loc:
        return ""
    if isinstance(loc, str):
        return loc
    if isinstance(loc, dict):
        addr = loc.get("address", {}) or {}
        parts = [
            addr.get("addressLocality", ""),
            addr.get("addressRegion", ""),
            addr.get("addressCountry", ""),
        ]
        return ", ".join(p for p in parts if p)
    if isinstance(loc, list) and loc:
        return _extract_ld_location(loc[0])
    return ""
