"""Add detailed notes field for job LLM analysis."""

from sqlite3 import Cursor

from backend.db.migrations.helpers import column_names

version = 10
name = "add_job_llm_notes"


def upgrade(cursor: Cursor) -> None:
    if "llm_notes" not in column_names(cursor, "job_search_results"):
        cursor.execute("ALTER TABLE job_search_results ADD COLUMN llm_notes TEXT")

