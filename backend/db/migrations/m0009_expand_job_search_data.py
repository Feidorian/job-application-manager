"""Add job filter tables and extend job search result fields."""

from sqlite3 import Cursor

from backend.db.migrations.helpers import column_names, execute_statements, table_exists

version = 9
name = "expand_job_search_data"


def upgrade(cursor: Cursor) -> None:
    if not table_exists(cursor, "job_search_filters"):
        cursor.execute(
            """
            CREATE TABLE job_search_filters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                keyword TEXT NOT NULL,
                filter_type TEXT NOT NULL,
                weight REAL DEFAULT 1.0,
                source TEXT,
                match_count INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

    if not table_exists(cursor, "suggested_bans"):
        cursor.execute(
            """
            CREATE TABLE suggested_bans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_name TEXT NOT NULL,
                reason TEXT,
                job_url TEXT,
                llm_confidence REAL,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

    jsr_columns = column_names(cursor, "job_search_results")
    if "llm_score" not in jsr_columns:
        cursor.execute("ALTER TABLE job_search_results ADD COLUMN llm_score INTEGER")
    if "llm_analysis" not in jsr_columns:
        cursor.execute("ALTER TABLE job_search_results ADD COLUMN llm_analysis TEXT")
    if "llm_analyzed_at" not in jsr_columns:
        cursor.execute("ALTER TABLE job_search_results ADD COLUMN llm_analyzed_at TIMESTAMP")
    if "is_mismatch" not in jsr_columns:
        cursor.execute("ALTER TABLE job_search_results ADD COLUMN is_mismatch INTEGER DEFAULT 0")
    if "is_hidden" not in jsr_columns:
        cursor.execute("ALTER TABLE job_search_results ADD COLUMN is_hidden INTEGER DEFAULT 0")
    if "first_seen_at" not in jsr_columns:
        cursor.execute("ALTER TABLE job_search_results ADD COLUMN first_seen_at TIMESTAMP")
        if "searched_at" in jsr_columns:
            cursor.execute(
                "UPDATE job_search_results SET first_seen_at = searched_at WHERE first_seen_at IS NULL"
            )
    if "last_seen_at" not in jsr_columns:
        cursor.execute("ALTER TABLE job_search_results ADD COLUMN last_seen_at TIMESTAMP")
        if "searched_at" in jsr_columns:
            cursor.execute(
                "UPDATE job_search_results SET last_seen_at = searched_at WHERE last_seen_at IS NULL"
            )

    execute_statements(
        cursor,
        (
            "CREATE INDEX IF NOT EXISTS idx_job_search_results_first_seen_at ON job_search_results(first_seen_at DESC)",
            "CREATE INDEX IF NOT EXISTS idx_job_search_results_last_seen_at ON job_search_results(last_seen_at DESC)",
            "CREATE INDEX IF NOT EXISTS idx_job_search_results_job_url ON job_search_results(job_url)",
            "CREATE INDEX IF NOT EXISTS idx_job_search_results_llm_score ON job_search_results(llm_score DESC)",
            "CREATE INDEX IF NOT EXISTS idx_job_search_results_is_hidden ON job_search_results(is_hidden)",
            "CREATE INDEX IF NOT EXISTS idx_job_search_filters_type ON job_search_filters(filter_type)",
            "CREATE INDEX IF NOT EXISTS idx_job_search_filters_keyword ON job_search_filters(keyword)",
            "CREATE INDEX IF NOT EXISTS idx_suggested_bans_status ON suggested_bans(status)",
            "CREATE INDEX IF NOT EXISTS idx_suggested_bans_company ON suggested_bans(company_name)",
        ),
    )

