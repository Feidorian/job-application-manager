"""Add banned sources table."""

from sqlite3 import Cursor

from backend.db.migrations.helpers import execute_statements, table_exists

version = 7
name = "add_banned_sources"


def upgrade(cursor: Cursor) -> None:
    if not table_exists(cursor, "banned_sources"):
        cursor.execute(
            """
            CREATE TABLE banned_sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                reason TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
    execute_statements(
        cursor,
        (
            "CREATE INDEX IF NOT EXISTS idx_banned_sources_name ON banned_sources(name)",
        ),
    )

