"""
core/company_discovery.py – Discovers new companies from public sources:
Y Combinator directory, Forbes AI 50 (scraped), a16z / Sequoia portfolio pages.
All discovered companies are stored in the DB and queued for ATS resolution.
"""

from __future__ import annotations

import asyncio
import json
import re

import aiohttp

from core.logger import get_logger
from storage.models import ATSType, CompanyCategory

log = get_logger("company_discovery")

_TIMEOUT = aiohttp.ClientTimeout(total=30)


async def discover_yc_companies(session: aiohttp.ClientSession) -> list[dict]:
    """
    Fetch companies from YC's public API.
    Returns list of {name, website, source}.
    """
    companies = []
    try:
        url = "https://api.ycombinator.com/v0.1/companies?batch=W24&batch=S23&batch=W23"
        async with session.get(url, timeout=_TIMEOUT) as resp:
            if resp.status != 200:
                raise ValueError(f"HTTP {resp.status}")
            data = await resp.json(content_type=None)
            for c in data.get("companies", []):
                name = c.get("name", "").strip()
                website = c.get("url", "") or c.get("website", "")
                if name:
                    companies.append({
                        "name": name,
                        "website": _clean_url(website),
                        "category": CompanyCategory.YC_STARTUP,
                        "source": "yc",
                    })
        log.info("yc_discovered", count=len(companies))
    except Exception as exc:
        log.warning("yc_discovery_failed", error=str(exc))
        # Fallback: hardcoded recent notable YC AI companies
        companies = _YC_FALLBACK
    return companies


async def discover_forbes_ai50(session: aiohttp.ClientSession) -> list[dict]:
    """Scrape Forbes AI 50 list page for company names."""
    companies = []
    try:
        url = "https://www.forbes.com/lists/ai50/"
        async with session.get(
            url, timeout=_TIMEOUT,
            headers={"User-Agent": "Mozilla/5.0 (compatible; JobMonitorBot/1.0)"}
        ) as resp:
            html = await resp.text(errors="ignore")
            # Forbes embeds list data in a script tag as JSON
            m = re.search(r'"listItems"\s*:\s*(\[.*?\])', html, re.S)
            if m:
                items = json.loads(m.group(1))
                for item in items:
                    name = (item.get("name") or item.get("organizationName") or "").strip()
                    if name:
                        companies.append({
                            "name": name,
                            "website": "",
                            "category": CompanyCategory.AI,
                            "source": "forbes_ai50",
                        })
        log.info("forbes_ai50_discovered", count=len(companies))
    except Exception as exc:
        log.warning("forbes_ai50_failed", error=str(exc))
    return companies


async def discover_a16z_portfolio(session: aiohttp.ClientSession) -> list[dict]:
    """Fetch a16z portfolio from their public API endpoint."""
    companies = []
    try:
        url = "https://a16z.com/portfolio/"
        async with session.get(
            url, timeout=_TIMEOUT,
            headers={"User-Agent": "Mozilla/5.0"}
        ) as resp:
            html = await resp.text(errors="ignore")
            # Extract company names from portfolio cards
            names = re.findall(r'class="[^"]*portfolio[^"]*"[^>]*>\s*<[^>]+>([^<]{2,60})<', html)
            for name in set(names):
                name = name.strip()
                if len(name) > 2:
                    companies.append({
                        "name": name,
                        "website": "",
                        "category": CompanyCategory.UNICORN,
                        "source": "a16z",
                    })
        log.info("a16z_discovered", count=len(companies))
    except Exception as exc:
        log.warning("a16z_failed", error=str(exc))
    return companies


async def discover_sequoia_portfolio(session: aiohttp.ClientSession) -> list[dict]:
    """Fetch Sequoia portfolio companies."""
    companies = []
    try:
        url = "https://www.sequoiacap.com/companies/"
        async with session.get(
            url, timeout=_TIMEOUT,
            headers={"User-Agent": "Mozilla/5.0"}
        ) as resp:
            html = await resp.text(errors="ignore")
            # Sequoia uses data attributes for company names
            names = re.findall(r'data-company-name="([^"]{2,80})"', html)
            alt_names = re.findall(r'"companyName"\s*:\s*"([^"]{2,80})"', html)
            for name in set(names + alt_names):
                name = name.strip()
                if name:
                    companies.append({
                        "name": name,
                        "website": "",
                        "category": CompanyCategory.UNICORN,
                        "source": "sequoia",
                    })
        log.info("sequoia_discovered", count=len(companies))
    except Exception as exc:
        log.warning("sequoia_failed", error=str(exc))
    return companies


async def run_all_discovery(session: aiohttp.ClientSession) -> list[dict]:
    """Run all discovery sources concurrently, deduplicate by name."""
    results = await asyncio.gather(
        discover_yc_companies(session),
        discover_forbes_ai50(session),
        discover_a16z_portfolio(session),
        discover_sequoia_portfolio(session),
        return_exceptions=True,
    )
    seen: set[str] = set()
    merged: list[dict] = []
    for batch in results:
        if isinstance(batch, list):
            for c in batch:
                key = c["name"].lower().strip()
                if key and key not in seen:
                    seen.add(key)
                    merged.append(c)
    log.info("discovery_complete", total_companies=len(merged))
    return merged


def _clean_url(url: str) -> str:
    url = url.strip().rstrip("/")
    if url and not url.startswith("http"):
        url = "https://" + url
    return url


# Fallback list of notable YC AI companies (used if API is unavailable)
_YC_FALLBACK: list[dict] = [
    {"name": "Together AI",   "website": "together.ai",      "category": CompanyCategory.AI,         "source": "yc"},
    {"name": "Cognition AI",  "website": "cognition.ai",     "category": CompanyCategory.AI,         "source": "yc"},
    {"name": "Imbue",         "website": "imbue.com",        "category": CompanyCategory.AI,         "source": "yc"},
    {"name": "Harvey AI",     "website": "harvey.ai",        "category": CompanyCategory.AI,         "source": "yc"},
    {"name": "Glean",         "website": "glean.com",        "category": CompanyCategory.AI,         "source": "yc"},
    {"name": "Retool",        "website": "retool.com",       "category": CompanyCategory.YC_STARTUP, "source": "yc"},
    {"name": "Deel",          "website": "deel.com",         "category": CompanyCategory.YC_STARTUP, "source": "yc"},
    {"name": "Brex",          "website": "brex.com",         "category": CompanyCategory.YC_STARTUP, "source": "yc"},
    {"name": "Rippling",      "website": "rippling.com",     "category": CompanyCategory.YC_STARTUP, "source": "yc"},
    {"name": "Scale AI",      "website": "scale.com",        "category": CompanyCategory.AI,         "source": "yc"},
    {"name": "Replit",        "website": "replit.com",       "category": CompanyCategory.YC_STARTUP, "source": "yc"},
    {"name": "Codeium",       "website": "codeium.com",      "category": CompanyCategory.AI,         "source": "yc"},
    {"name": "Modal",         "website": "modal.com",        "category": CompanyCategory.YC_STARTUP, "source": "yc"},
    {"name": "Supabase",      "website": "supabase.com",     "category": CompanyCategory.YC_STARTUP, "source": "yc"},
    {"name": "Vercel",        "website": "vercel.com",       "category": CompanyCategory.YC_STARTUP, "source": "yc"},
]
