"""
storage/models.py – Extended ORM models with dynamic company registry,
ATS detection, job classification, resume scoring, and metrics.
"""

from __future__ import annotations

import enum
import hashlib
from datetime import datetime

from sqlalchemy import (
    Boolean, Column, DateTime, Enum, Float, Index, Integer,
    JSON, String, Text, UniqueConstraint,
)
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()


def _utcnow() -> datetime:
    return datetime.utcnow()


# ── Enumerations ──────────────────────────────────────────────────────────────

class CompanyCategory(str, enum.Enum):
    BIG_TECH       = "big_tech"
    AI             = "ai"
    QUANT          = "quant"
    UNICORN        = "unicorn"
    CYBERSECURITY  = "cybersecurity"
    CLOUD          = "cloud"
    SEMICONDUCTOR  = "semiconductor"
    YC_STARTUP     = "yc_startup"
    OTHER          = "other"


class ATSType(str, enum.Enum):
    GREENHOUSE      = "greenhouse"
    LEVER           = "lever"
    ASHBY           = "ashby"
    WORKDAY         = "workday"
    SMARTRECRUITERS = "smartrecruiters"
    ICIMS           = "icims"
    TALEO           = "taleo"
    JOBVITE         = "jobvite"
    DIRECT_API      = "direct_api"
    PLAYWRIGHT      = "playwright"
    UNKNOWN         = "unknown"


class JobCategory(str, enum.Enum):
    SOFTWARE_ENGINEERING = "software_engineering"
    AI_ML                = "ai_ml"
    GENAI                = "genai"
    DATA_ENGINEERING     = "data_engineering"
    QUANT                = "quant"
    SECURITY             = "security"
    DEVOPS               = "devops"
    INTERNSHIP           = "internship"
    NEW_GRAD             = "new_grad"
    OTHER                = "other"


# ── Company Registry ──────────────────────────────────────────────────────────

class Company(Base):
    __tablename__ = "companies"
    __table_args__ = (
        Index("ix_companies_category", "category"),
        Index("ix_companies_ats_type", "ats_type"),
        Index("ix_companies_active", "active"),
    )

    id             = Column(Integer, primary_key=True)
    name           = Column(String(256), unique=True, nullable=False)
    slug           = Column(String(256), unique=True)          # url-safe identifier
    category       = Column(Enum(CompanyCategory), default=CompanyCategory.OTHER)
    ats_type       = Column(Enum(ATSType), default=ATSType.UNKNOWN)
    ats_identifier = Column(String(256))                       # board token / slug
    careers_url    = Column(Text)                              # discovered careers page
    website        = Column(String(512))
    source         = Column(String(128))                       # yc, forbes_ai50, manual…
    active         = Column(Boolean, default=True)
    last_scanned   = Column(DateTime)
    scan_failures  = Column(Integer, default=0)
    jobs_found     = Column(Integer, default=0)
    extra          = Column(JSON)                              # arbitrary metadata
    created_at     = Column(DateTime, default=_utcnow)
    updated_at     = Column(DateTime, default=_utcnow, onupdate=_utcnow)


# ── Job ───────────────────────────────────────────────────────────────────────

class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("fingerprint", name="uq_job_fingerprint"),
        Index("ix_jobs_company",       "company"),
        Index("ix_jobs_category",      "category"),
        Index("ix_jobs_discovered_at", "discovered_at"),
        Index("ix_jobs_notified",      "notified"),
    )

    id              = Column(Integer, primary_key=True)
    job_id          = Column(String(512))
    fingerprint     = Column(String(64), nullable=False, index=True)
    company         = Column(String(256), nullable=False)
    company_id      = Column(Integer)                          # FK → companies.id
    title           = Column(String(512), nullable=False)
    location        = Column(String(512))
    url             = Column(Text, nullable=False)
    posted_date     = Column(String(64))
    employment_type = Column(String(128))
    connector_type  = Column(String(64))
    category        = Column(Enum(JobCategory), default=JobCategory.OTHER)
    description     = Column(Text)                             # raw JD text (optional)
    resume_score    = Column(Float)                            # 0-100 match %
    missing_skills  = Column(JSON)                             # list[str]
    notified        = Column(Boolean, default=False)
    discovered_at   = Column(DateTime, default=_utcnow)
    last_seen_at    = Column(DateTime, default=_utcnow)

    @staticmethod
    def make_fingerprint(company: str, title: str, location: str, url: str) -> str:
        """Always hash company+title+location+url for consistency."""
        raw = f"{company.lower()}|{title.lower()}|{(location or '').lower()}|{url}"
        return hashlib.sha256(raw.encode()).hexdigest()[:32]


# ── Audit / History ───────────────────────────────────────────────────────────

class JobHistory(Base):
    __tablename__ = "job_history"
    __table_args__ = (
        Index("ix_jh_run_at",   "run_at"),
        Index("ix_jh_connector","connector"),
    )

    id              = Column(Integer, primary_key=True)
    run_at          = Column(DateTime, default=_utcnow)
    connector       = Column(String(128))
    company         = Column(String(256))
    job_fingerprint = Column(String(64))
    action          = Column(String(32))   # new | seen | error
    detail          = Column(Text)


class FailedSource(Base):
    __tablename__ = "failed_sources"
    __table_args__ = (
        Index("ix_fs_run_at", "run_at"),
    )

    id          = Column(Integer, primary_key=True)
    run_at      = Column(DateTime, default=_utcnow)
    connector   = Column(String(128))
    company     = Column(String(256))
    error       = Column(Text)
    http_status = Column(Integer)


# ── Scan Metrics ──────────────────────────────────────────────────────────────

class ScanMetric(Base):
    """One row per completed scan run."""
    __tablename__ = "scan_metrics"
    __table_args__ = (
        Index("ix_sm_started_at", "started_at"),
    )

    id                   = Column(Integer, primary_key=True)
    started_at           = Column(DateTime, default=_utcnow)
    finished_at          = Column(DateTime)
    duration_seconds     = Column(Float)
    companies_scanned    = Column(Integer, default=0)
    jobs_found           = Column(Integer, default=0)
    jobs_added           = Column(Integer, default=0)
    failures             = Column(Integer, default=0)
    ats_distribution     = Column(JSON)    # {"greenhouse": 40, "lever": 20, …}
