-- Migration 001 – run manually if not using SQLAlchemy auto-create
-- SQLAlchemy create_all handles this automatically on startup.

CREATE TABLE IF NOT EXISTS companies (
    id SERIAL PRIMARY KEY, name VARCHAR(256) UNIQUE NOT NULL,
    slug VARCHAR(256) UNIQUE, category VARCHAR(64) DEFAULT 'other',
    ats_type VARCHAR(64) DEFAULT 'unknown', ats_identifier VARCHAR(256),
    careers_url TEXT, website VARCHAR(512), source VARCHAR(128),
    active BOOLEAN DEFAULT TRUE, last_scanned TIMESTAMP,
    scan_failures INTEGER DEFAULT 0, jobs_found INTEGER DEFAULT 0,
    extra JSONB, created_at TIMESTAMP DEFAULT NOW(), updated_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_companies_category ON companies(category);
CREATE INDEX IF NOT EXISTS ix_companies_ats_type ON companies(ats_type);
CREATE INDEX IF NOT EXISTS ix_companies_active   ON companies(active);

CREATE TABLE IF NOT EXISTS jobs (
    id SERIAL PRIMARY KEY, job_id VARCHAR(512),
    fingerprint VARCHAR(64) NOT NULL CONSTRAINT uq_job_fingerprint UNIQUE,
    company VARCHAR(256) NOT NULL, company_id INTEGER,
    title VARCHAR(512) NOT NULL, location VARCHAR(512), url TEXT NOT NULL,
    posted_date VARCHAR(64), employment_type VARCHAR(128), connector_type VARCHAR(64),
    category VARCHAR(64) DEFAULT 'other', description TEXT,
    resume_score FLOAT, missing_skills JSONB,
    notified BOOLEAN DEFAULT FALSE,
    discovered_at TIMESTAMP DEFAULT NOW(), last_seen_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_jobs_company       ON jobs(company);
CREATE INDEX IF NOT EXISTS ix_jobs_category      ON jobs(category);
CREATE INDEX IF NOT EXISTS ix_jobs_discovered_at ON jobs(discovered_at);
CREATE INDEX IF NOT EXISTS ix_jobs_notified      ON jobs(notified);

CREATE TABLE IF NOT EXISTS job_history (
    id SERIAL PRIMARY KEY, run_at TIMESTAMP DEFAULT NOW(),
    connector VARCHAR(128), company VARCHAR(256),
    job_fingerprint VARCHAR(64), action VARCHAR(32), detail TEXT
);
CREATE INDEX IF NOT EXISTS ix_jh_run_at    ON job_history(run_at);
CREATE INDEX IF NOT EXISTS ix_jh_connector ON job_history(connector);

CREATE TABLE IF NOT EXISTS failed_sources (
    id SERIAL PRIMARY KEY, run_at TIMESTAMP DEFAULT NOW(),
    connector VARCHAR(128), company VARCHAR(256), error TEXT, http_status INTEGER
);
CREATE INDEX IF NOT EXISTS ix_fs_run_at ON failed_sources(run_at);

CREATE TABLE IF NOT EXISTS scan_metrics (
    id SERIAL PRIMARY KEY, started_at TIMESTAMP DEFAULT NOW(),
    finished_at TIMESTAMP, duration_seconds FLOAT,
    companies_scanned INTEGER DEFAULT 0, jobs_found INTEGER DEFAULT 0,
    jobs_added INTEGER DEFAULT 0, failures INTEGER DEFAULT 0,
    ats_distribution JSONB
);
CREATE INDEX IF NOT EXISTS ix_sm_started_at ON scan_metrics(started_at);
