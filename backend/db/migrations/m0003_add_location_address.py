"""Add applications.location_address column."""

from sqlite3 import Cursor

from backend.db.migrations.helpers import column_names

version = 3
name = "add_location_address"


def upgrade(cursor: Cursor) -> None:
    if "location_address" not in column_names(cursor, "applications"):
        cursor.execute("ALTER TABLE applications ADD COLUMN location_address TEXT")

