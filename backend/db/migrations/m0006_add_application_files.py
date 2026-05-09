"""Add application file storage table."""

from sqlite3 import Cursor

from backend.db.migrations.helpers import execute_statements, table_exists

version = 6
name = "add_application_files"


def upgrade(cursor: Cursor) -> None:
    if not table_exists(cursor, "application_files"):
        cursor.execute(
            """
            CREATE TABLE application_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                application_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                file_data BLOB NOT NULL,
                file_size INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
            )
            """
        )
    execute_statements(
        cursor,
        (
            "CREATE INDEX IF NOT EXISTS idx_application_files_application_id ON application_files(application_id)",
        ),
    )

