"""Track search offsets for job scraping pagination."""

from sqlite3 import Cursor

from backend.db.migrations.helpers import column_names

version = 13
name = "add_search_offset"


def upgrade(cursor: Cursor) -> None:
    if "search_offset" not in column_names(cursor, "job_search_results"):
        cursor.execute("ALTER TABLE job_search_results ADD COLUMN search_offset INTEGER DEFAULT 0")

