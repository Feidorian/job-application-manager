"""Add matched and missing skills fields for LLM output."""

from sqlite3 import Cursor

from backend.db.migrations.helpers import column_names

version = 12
name = "add_skill_match_columns"


def upgrade(cursor: Cursor) -> None:
    jsr_columns = column_names(cursor, "job_search_results")
    if "matched_skills" not in jsr_columns:
        cursor.execute("ALTER TABLE job_search_results ADD COLUMN matched_skills TEXT")
    if "missing_skills" not in jsr_columns:
        cursor.execute("ALTER TABLE job_search_results ADD COLUMN missing_skills TEXT")

