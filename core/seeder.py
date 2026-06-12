"""
core/seeder.py – Seeds the DB with pre-defined companies on first run.
Idempotent: safe to call multiple times.
"""

from __future__ import annotations

from storage.company_registry import SEED_COMPANIES
from storage.database import get_session, upsert_company
from core.logger import get_logger

log = get_logger("seeder")


async def seed_companies() -> int:
    """Insert seed companies into DB. Returns count of newly added."""
    added = 0
    async with get_session() as session:
        for seed in SEED_COMPANIES:
            _, is_new = await upsert_company(session, {
                "name": seed.name,
                "slug": seed.slug,
                "category": seed.category,
                "ats_type": seed.ats_type,
                "ats_identifier": seed.ats_identifier,
                "careers_url": seed.careers_url,
                "website": seed.website,
                "source": seed.source,
                "active": True,
            })
            if is_new:
                added += 1

    log.info("seed_complete", total=len(SEED_COMPANIES), newly_added=added)
    return added
