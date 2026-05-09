"""Add job search results table."""

from sqlite3 import Cursor

from backend.db.migrations.helpers import execute_statements, table_exists

version = 8
name = "add_job_search_results"


def upgrade(cursor: Cursor) -> None:
    if not table_exists(cursor, "job_search_results"):
        cursor.execute(
            """
            CREATE TABLE job_search_results (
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
                llm_analyzed_at TIMESTAMP,
                is_mismatch INTEGER DEFAULT 0,
                is_hidden INTEGER DEFAULT 0
            )
            """
        )
    execute_statements(
        cursor,
        (
            "CREATE INDEX IF NOT EXISTS idx_job_search_results_first_seen_at ON job_search_results(first_seen_at DESC)",
            "CREATE INDEX IF NOT EXISTS idx_job_search_results_last_seen_at ON job_search_results(last_seen_at DESC)",
            "CREATE INDEX IF NOT EXISTS idx_job_search_results_job_url ON job_search_results(job_url)",
            "CREATE INDEX IF NOT EXISTS idx_job_search_results_llm_score ON job_search_results(llm_score DESC)",
            "CREATE INDEX IF NOT EXISTS idx_job_search_results_is_hidden ON job_search_results(is_hidden)",
        ),
    )

