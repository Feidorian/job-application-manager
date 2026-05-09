"""Database schema definitions for JAM."""

SCHEMA_VERSION = 15

TABLES = """
-- Companies table
CREATE TABLE IF NOT EXISTS companies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE CHECK (length(trim(name)) > 0),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Company aliases for matching
CREATE TABLE IF NOT EXISTS company_aliases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL,
    alias TEXT NOT NULL UNIQUE,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
);

-- Resumes table
CREATE TABLE IF NOT EXISTS resumes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    label TEXT NOT NULL,
    version INTEGER NOT NULL,
    description TEXT,
    pdf_blob BLOB NOT NULL,
    file_hash TEXT NOT NULL UNIQUE,
    extracted_text TEXT,
    structured_content TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Applications table with soft delete support
-- Note: status is tracked via application_events table (event sourcing)
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL,
    company_name_raw TEXT NOT NULL CHECK (length(trim(company_name_raw)) > 0),
    position TEXT NOT NULL CHECK (length(trim(position)) > 0),
    applied_at DATE NOT NULL,
    source TEXT,
    url TEXT,
    notes TEXT,
    resume_id INTEGER,
    work_location TEXT,
    location_address TEXT,
    is_deleted INTEGER NOT NULL DEFAULT 0,
    deleted_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE RESTRICT,
    FOREIGN KEY (resume_id) REFERENCES resumes(id) ON DELETE RESTRICT
);

-- Application events for tracking status changes (event sourcing)
-- Each application can only have one event per status (unique constraint)
CREATE TABLE IF NOT EXISTS application_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL,
    from_status TEXT,
    to_status TEXT NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    notes TEXT,
    FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE,
    UNIQUE(application_id, to_status)
);

-- Goals table
CREATE TABLE IF NOT EXISTS goals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    goal_type TEXT NOT NULL,
    target_count INTEGER NOT NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Application notes table
CREATE TABLE IF NOT EXISTS application_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL,
    content TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
);

-- User config table
CREATE TABLE IF NOT EXISTS user_config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Banned companies table (for tracking scammy companies)
CREATE TABLE IF NOT EXISTS banned_companies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    reason TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Banned sources/platforms table (for tracking platforms to avoid)
CREATE TABLE IF NOT EXISTS banned_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    reason TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Application files table (stores images as BLOBs)
CREATE TABLE IF NOT EXISTS application_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL,
    filename TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    file_data BLOB NOT NULL,
    file_size INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
);

-- Job search results table (stores aggregated job listings with LLM analysis)
CREATE TABLE IF NOT EXISTS job_search_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    location TEXT,
    date_posted TEXT,
    job_url TEXT NOT NULL UNIQUE,
    site_source TEXT NOT NULL,
    description TEXT,
    salary_min REAL,
    salary_max REAL,
    job_type TEXT,
    search_keywords TEXT,
    first_seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    llm_score INTEGER,
    llm_analysis TEXT,
    llm_notes TEXT,
    llm_analyzed_at TIMESTAMP,
    is_mismatch INTEGER DEFAULT 0,
    is_hidden INTEGER DEFAULT 0,
    is_applied INTEGER DEFAULT 0,
    applied_at TIMESTAMP,
    matched_skills TEXT,
    missing_skills TEXT,
    search_offset INTEGER DEFAULT 0
);

-- Job search learned filters table
CREATE TABLE IF NOT EXISTS job_search_filters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    keyword TEXT NOT NULL,
    filter_type TEXT NOT NULL,
    weight REAL DEFAULT 1.0,
    source TEXT,
    match_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Suggested bans queue table
CREATE TABLE IF NOT EXISTS suggested_bans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_name TEXT NOT NULL,
    reason TEXT,
    job_url TEXT,
    llm_confidence REAL,
    status TEXT DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Schema version tracking
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY
);
"""

INDEXES = """
-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_applications_company_id ON applications(company_id);
CREATE INDEX IF NOT EXISTS idx_applications_applied_at ON applications(applied_at);
CREATE INDEX IF NOT EXISTS idx_applications_is_deleted ON applications(is_deleted);
CREATE INDEX IF NOT EXISTS idx_applications_work_location ON applications(work_location);
CREATE INDEX IF NOT EXISTS idx_applications_resume_id ON applications(resume_id);
CREATE INDEX IF NOT EXISTS idx_application_events_application_id ON application_events(application_id);
CREATE INDEX IF NOT EXISTS idx_application_events_timestamp ON application_events(application_id, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_application_notes_application_id ON application_notes(application_id);
CREATE INDEX IF NOT EXISTS idx_company_aliases_company_id ON company_aliases(company_id);
CREATE INDEX IF NOT EXISTS idx_company_aliases_alias ON company_aliases(alias);
CREATE INDEX IF NOT EXISTS idx_goals_period ON goals(period_start, period_end);
CREATE INDEX IF NOT EXISTS idx_banned_companies_name ON banned_companies(name);
CREATE INDEX IF NOT EXISTS idx_banned_sources_name ON banned_sources(name);
CREATE INDEX IF NOT EXISTS idx_application_files_application_id ON application_files(application_id);
CREATE INDEX IF NOT EXISTS idx_resumes_file_hash ON resumes(file_hash);
CREATE INDEX IF NOT EXISTS idx_job_search_results_first_seen_at ON job_search_results(first_seen_at DESC);
CREATE INDEX IF NOT EXISTS idx_job_search_results_last_seen_at ON job_search_results(last_seen_at DESC);
CREATE INDEX IF NOT EXISTS idx_job_search_results_job_url ON job_search_results(job_url);
CREATE INDEX IF NOT EXISTS idx_job_search_results_llm_score ON job_search_results(llm_score DESC);
CREATE INDEX IF NOT EXISTS idx_job_search_results_is_hidden ON job_search_results(is_hidden);
CREATE INDEX IF NOT EXISTS idx_job_search_filters_type ON job_search_filters(filter_type);
CREATE INDEX IF NOT EXISTS idx_job_search_filters_keyword ON job_search_filters(keyword);
CREATE INDEX IF NOT EXISTS idx_suggested_bans_status ON suggested_bans(status);
CREATE INDEX IF NOT EXISTS idx_suggested_bans_company ON suggested_bans(company_name);
"""

