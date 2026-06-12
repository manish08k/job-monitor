"""
storage/database.py – Async engine, session factory, and all CRUD helpers.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from typing import AsyncGenerator

from sqlalchemy import select, update, func, case
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.dialects.postgresql import insert as pg_insert

from storage.models import (
    ATSType, Base, Company, CompanyCategory, FailedSource,
    Job, JobCategory, JobHistory, ScanMetric,
)

_engine = None
_session_factory: async_sessionmaker | None = None


def init_engine(database_url: str, pool_size: int = 10,
                max_overflow: int = 20, echo: bool = False):
    global _engine, _session_factory
    async_url = database_url.replace("postgresql://", "postgresql+asyncpg://")
    _engine = create_async_engine(
        async_url, pool_size=pool_size, max_overflow=max_overflow, echo=echo,
    )
    _session_factory = async_sessionmaker(_engine, expire_on_commit=False)


async def create_tables():
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with _session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# ── Company CRUD ──────────────────────────────────────────────────────────────

async def upsert_company(session: AsyncSession, data: dict) -> tuple[Company, bool]:
    """Insert or update company by name. Returns (company, is_new)."""
    stmt = (
        pg_insert(Company)
        .values(**data)
        .on_conflict_do_update(
            index_elements=["name"],
            set_={
                "ats_type":       data.get("ats_type", ATSType.UNKNOWN),
                "ats_identifier": data.get("ats_identifier", ""),
                "careers_url":    data.get("careers_url", ""),
                "updated_at":     datetime.utcnow(),
            },
        )
        .returning(Company.id, Company.created_at, Company.updated_at)
    )
    result = await session.execute(stmt)
    row = result.fetchone()
    is_new = abs((row.updated_at - row.created_at).total_seconds()) < 5
    company = await session.get(Company, row.id)
    return company, is_new


async def get_active_companies(session: AsyncSession) -> list[Company]:
    result = await session.execute(
        select(Company).where(Company.active == True).order_by(Company.id)
    )
    return list(result.scalars().all())


async def get_companies_needing_ats_resolution(session: AsyncSession) -> list[Company]:
    result = await session.execute(
        select(Company).where(
            Company.active == True,
            Company.ats_type == ATSType.UNKNOWN,
        )
    )
    return list(result.scalars().all())


async def update_company_scan(session: AsyncSession, company_id: int,
                               jobs_found: int, failed: bool = False):
    vals: dict = {"last_scanned": datetime.utcnow()}
    if failed:
        vals["scan_failures"] = Company.scan_failures + 1
    else:
        vals["jobs_found"] = Company.jobs_found + jobs_found
        vals["scan_failures"] = 0
    await session.execute(update(Company).where(Company.id == company_id).values(**vals))


# ── Job CRUD ──────────────────────────────────────────────────────────────────

async def upsert_job(session: AsyncSession, job_data: dict) -> tuple[Job, bool]:
    """Insert job if new. Returns (job, is_new)."""
    fingerprint = Job.make_fingerprint(
        job_data.get("company", ""),
        job_data.get("title", ""),
        job_data.get("location", ""),
        job_data.get("url", ""),
    )
    now = datetime.utcnow()
    stmt = (
        pg_insert(Job)
        .values(
            job_id=job_data.get("job_id"),
            fingerprint=fingerprint,
            company=job_data.get("company", ""),
            company_id=job_data.get("company_id"),
            title=job_data.get("title", ""),
            location=job_data.get("location", ""),
            url=job_data.get("url", ""),
            posted_date=job_data.get("posted_date"),
            employment_type=job_data.get("employment_type"),
            connector_type=job_data.get("connector_type"),
            category=job_data.get("category", JobCategory.OTHER),
            description=job_data.get("description"),
            resume_score=job_data.get("resume_score"),
            missing_skills=job_data.get("missing_skills"),
            discovered_at=now,
            last_seen_at=now,
        )
        .on_conflict_do_update(
            constraint="uq_job_fingerprint",
            set_={"last_seen_at": now},
        )
        .returning(Job.id, Job.discovered_at, Job.last_seen_at)
    )
    result = await session.execute(stmt)
    row = result.fetchone()
    is_new = abs((row.last_seen_at - row.discovered_at).total_seconds()) < 5
    job = await session.get(Job, row.id)
    return job, is_new


async def mark_notified(session: AsyncSession, job_id: int):
    await session.execute(update(Job).where(Job.id == job_id).values(notified=True))


# ── Audit / History ───────────────────────────────────────────────────────────

async def log_history(session: AsyncSession, connector: str, company: str,
                      fingerprint: str, action: str, detail: str = ""):
    session.add(JobHistory(
        connector=connector, company=company,
        job_fingerprint=fingerprint, action=action, detail=detail,
    ))


async def log_failure(session: AsyncSession, connector: str, company: str,
                      error: str, http_status: int | None = None):
    session.add(FailedSource(
        connector=connector, company=company,
        error=error, http_status=http_status,
    ))


# ── Metrics ───────────────────────────────────────────────────────────────────

async def save_scan_metric(session: AsyncSession, metric: dict) -> ScanMetric:
    m = ScanMetric(**metric)
    session.add(m)
    await session.flush()
    return m


# ── Stats ─────────────────────────────────────────────────────────────────────

async def get_daily_stats(session: AsyncSession) -> dict:
    since = datetime.utcnow() - timedelta(hours=24)
    result = await session.execute(
        select(
            func.count(Job.id).label("total"),
            func.count(case((Job.category == JobCategory.INTERNSHIP, 1))).label("internships"),
            func.count(case((Job.category == JobCategory.NEW_GRAD, 1))).label("new_grads"),
            func.count(case((Job.category.in_([JobCategory.AI_ML, JobCategory.GENAI]), 1))).label("ai_ml"),
            func.count(case((Job.category == JobCategory.SOFTWARE_ENGINEERING, 1))).label("sde"),
            func.count(case((Job.category == JobCategory.QUANT, 1))).label("quant"),
        ).where(Job.discovered_at >= since)
    )
    row = result.fetchone()
    top_q = await session.execute(
        select(Job.company, func.count(Job.id).label("cnt"))
        .where(Job.discovered_at >= since)
        .group_by(Job.company)
        .order_by(func.count(Job.id).desc())
        .limit(10)
    )
    top_companies = [(r.company, r.cnt) for r in top_q]

    # ATS distribution
    ats_q = await session.execute(
        select(Company.ats_type, func.count(Company.id).label("cnt"))
        .where(Company.active == True)
        .group_by(Company.ats_type)
    )
    ats_dist = {str(r.ats_type): r.cnt for r in ats_q}

    return {
        "total": row.total or 0,
        "internships": row.internships or 0,
        "new_grads": row.new_grads or 0,
        "ai_ml": row.ai_ml or 0,
        "sde": row.sde or 0,
        "quant": row.quant or 0,
        "top_companies": top_companies,
        "ats_distribution": ats_dist,
    }


async def get_scan_metrics_summary(session: AsyncSession) -> dict:
    """Return average metrics over last 10 scans."""
    result = await session.execute(
        select(
            func.avg(ScanMetric.duration_seconds).label("avg_duration"),
            func.avg(ScanMetric.companies_scanned).label("avg_companies"),
            func.avg(ScanMetric.jobs_added).label("avg_new_jobs"),
            func.sum(ScanMetric.failures).label("total_failures"),
        ).order_by(ScanMetric.started_at.desc()).limit(10)
    )
    row = result.fetchone()
    return {
        "avg_duration_seconds": round(float(row.avg_duration or 0), 1),
        "avg_companies_scanned": int(row.avg_companies or 0),
        "avg_new_jobs_per_scan": round(float(row.avg_new_jobs or 0), 1),
        "total_failures_last_10": int(row.total_failures or 0),
    }
