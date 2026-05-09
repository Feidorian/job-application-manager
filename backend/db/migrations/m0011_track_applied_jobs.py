"""Add applied state tracking to job search results."""

from sqlite3 import Cursor

from backend.db.migrations.helpers import column_names

version = 11
name = "track_applied_jobs"


def upgrade(cursor: Cursor) -> None:
    jsr_columns = column_names(cursor, "job_search_results")
    if "is_applied" not in jsr_columns:
        cursor.execute("ALTER TABLE job_search_results ADD COLUMN is_applied INTEGER DEFAULT 0")
    if "applied_at" not in jsr_columns:
        cursor.execute("ALTER TABLE job_search_results ADD COLUMN applied_at TIMESTAMP")

