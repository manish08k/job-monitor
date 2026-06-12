"""
cli.py – Management CLI v2.

Commands:
  scan              Run one full scan immediately
  summary           Send today's daily summary to Telegram
  stats             Print DB statistics
  metrics           Show last-10-scan performance metrics
  test-telegram     Send a test notification
  init-db           Create/migrate DB tables and seed companies
  add-company       Add a company interactively
  list-companies    List all monitored companies
  resolve-ats       Run ATS auto-resolution for unknown companies
  discover          Run company discovery sources now
"""

from __future__ import annotations

import asyncio
import sys
from datetime import datetime, timedelta
from pathlib import Path

from core.config import get_config
from core.logger import setup_logging
from core.scanner import JobScanner
from core.seeder import seed_companies
from notifications.telegram import TelegramNotifier
from storage.database import (
    create_tables, get_daily_stats, get_scan_metrics_summary,
    get_session, init_engine, upsert_company,
)
from storage.models import ATSType, Company, CompanyCategory, FailedSource, Job


async def cmd_scan():
    config = get_config()
    notifier = TelegramNotifier(config.telegram)
    scanner = JobScanner(config, notifier)
    stats = await scanner.run_scan()
    print(f"\n✅ Scan complete in {stats.duration_seconds:.1f}s")
    print(f"   Companies: {stats.companies_scanned} | Found: {stats.jobs_found:,} | Added: {stats.jobs_added} | Failed: {stats.failures}")
    await notifier.close()


async def cmd_summary():
    config = get_config()
    notifier = TelegramNotifier(config.telegram)
    async with get_session() as session:
        stats = await get_daily_stats(session)
    await notifier.notify_daily_summary(stats)
    print("✅ Daily summary sent.")
    await notifier.close()


async def cmd_stats():
    from sqlalchemy import func, select
    async with get_session() as session:
        total = (await session.execute(select(func.count(Job.id)))).scalar()
        companies = (await session.execute(select(func.count(Company.id)))).scalar()
        new_today = (await session.execute(
            select(func.count(Job.id)).where(
                Job.discovered_at >= datetime.utcnow() - timedelta(hours=24)
            )
        )).scalar()
        failures = (await session.execute(
            select(func.count(FailedSource.id)).where(
                FailedSource.run_at >= datetime.utcnow() - timedelta(hours=24)
            )
        )).scalar()

    print(f"\n📊 Job Monitor Stats")
    print(f"   Companies in DB  : {companies}")
    print(f"   Total jobs in DB : {total:,}")
    print(f"   New jobs (24h)   : {new_today}")
    print(f"   Failures (24h)   : {failures}")


async def cmd_metrics():
    async with get_session() as session:
        m = await get_scan_metrics_summary(session)
    print(f"\n⚡ Scan Performance (last 10 runs)")
    print(f"   Avg duration     : {m['avg_duration_seconds']}s")
    print(f"   Avg companies    : {m['avg_companies_scanned']}")
    print(f"   Avg new jobs     : {m['avg_new_jobs_per_scan']}")
    print(f"   Total failures   : {m['total_failures_last_10']}")


async def cmd_test_telegram():
    config = get_config()
    notifier = TelegramNotifier(config.telegram)
    ok = await notifier.send_message(
        f"🧪 <b>Job Monitor v2 – Test</b>\n{datetime.utcnow().isoformat()}"
    )
    print("✅ Sent!" if ok else "❌ Failed – check TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID")
    await notifier.close()


async def cmd_init_db():
    config = get_config()
    init_engine(config.database.url)
    await create_tables()
    added = await seed_companies()
    print(f"✅ DB tables created. Seeded {added} new companies.")


async def cmd_add_company():
    print("Add company interactively")
    name = input("Company name: ").strip()
    website = input("Website (e.g. company.com): ").strip()
    ats_input = input("ATS type [greenhouse/lever/ashby/workday/unknown]: ").strip().lower()
    ats_map = {
        "greenhouse": ATSType.GREENHOUSE, "lever": ATSType.LEVER,
        "ashby": ATSType.ASHBY, "workday": ATSType.WORKDAY,
    }
    ats_type = ats_map.get(ats_input, ATSType.UNKNOWN)
    ats_id = ""
    if ats_type != ATSType.UNKNOWN:
        ats_id = input(f"ATS identifier (board token / slug): ").strip()
    cat_input = input("Category [big_tech/ai/quant/unicorn/cybersecurity/cloud/semiconductor/yc_startup/other]: ").strip()
    cat_map = {c.value: c for c in CompanyCategory}
    category = cat_map.get(cat_input, CompanyCategory.OTHER)

    slug = name.lower().replace(" ", "-")
    async with get_session() as session:
        company, is_new = await upsert_company(session, {
            "name": name, "slug": slug, "website": website,
            "ats_type": ats_type, "ats_identifier": ats_id,
            "category": category, "active": True, "source": "manual",
        })
    print(f"✅ {'Added' if is_new else 'Updated'}: {name}")


async def cmd_list_companies():
    from sqlalchemy import select
    async with get_session() as session:
        result = await session.execute(
            select(Company).where(Company.active == True).order_by(Company.category, Company.name)
        )
        companies = result.scalars().all()
    print(f"\n{'Name':<30} {'Category':<20} {'ATS':<18} {'Identifier':<20}")
    print("-" * 90)
    for c in companies:
        print(f"{c.name:<30} {str(c.category.value):<20} {str(c.ats_type.value):<18} {c.ats_identifier or '':<20}")
    print(f"\nTotal: {len(companies)} active companies")


async def cmd_resolve_ats():
    import aiohttp
    from core.ats_resolver import CareerPageResolver
    from storage.database import get_companies_needing_ats_resolution
    from sqlalchemy import update

    async with get_session() as db:
        companies = await get_companies_needing_ats_resolution(db)
    print(f"Resolving ATS for {len(companies)} companies…")

    async with aiohttp.ClientSession() as http:
        resolver = CareerPageResolver(http)
        for company in companies:
            result = await resolver.resolve(company.name, company.website or "", company.slug or "")
            async with get_session() as db:
                await db.execute(
                    update(Company).where(Company.id == company.id).values(
                        ats_type=result.ats_type, ats_identifier=result.ats_identifier,
                        careers_url=result.careers_url,
                    )
                )
            print(f"  {company.name:<30} → {result.ats_type} ({result.ats_identifier})")
    print("✅ ATS resolution complete.")


async def cmd_discover():
    import aiohttp
    from core.company_discovery import run_all_discovery
    async with aiohttp.ClientSession() as session:
        companies = await run_all_discovery(session)
    added = 0
    async with get_session() as db:
        for c in companies:
            _, is_new = await upsert_company(db, {
                "name": c["name"], "slug": c["name"].lower().replace(" ", "-"),
                "category": c.get("category", CompanyCategory.OTHER),
                "ats_type": ATSType.UNKNOWN, "website": c.get("website", ""),
                "source": c.get("source", "discovery"), "active": True,
            })
            if is_new:
                added += 1
    print(f"✅ Discovery complete: {len(companies)} found, {added} new.")


async def _main():
    setup_logging("INFO")
    config = get_config()
    init_engine(config.database.url)

    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    commands = {
        "scan":           cmd_scan,
        "summary":        cmd_summary,
        "stats":          cmd_stats,
        "metrics":        cmd_metrics,
        "test-telegram":  cmd_test_telegram,
        "init-db":        cmd_init_db,
        "add-company":    cmd_add_company,
        "list-companies": cmd_list_companies,
        "resolve-ats":    cmd_resolve_ats,
        "discover":       cmd_discover,
    }
    if cmd in commands:
        await commands[cmd]()
    else:
        print(__doc__)


if __name__ == "__main__":
    asyncio.run(_main())
