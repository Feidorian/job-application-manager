"""Add resumes table and applications.resume_id reference."""

from sqlite3 import Cursor

from backend.db.migrations.helpers import column_names, execute_statements, table_exists

version = 14
name = "add_resumes"


def upgrade(cursor: Cursor) -> None:
    if not table_exists(cursor, "resumes"):
        cursor.execute(
            """
            CREATE TABLE resumes (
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
            )
            """
        )

    if "resume_id" not in column_names(cursor, "applications"):
        cursor.execute(
            "ALTER TABLE applications ADD COLUMN resume_id INTEGER REFERENCES resumes(id) ON DELETE RESTRICT"
        )

    execute_statements(
        cursor,
        (
            "CREATE INDEX IF NOT EXISTS idx_applications_resume_id ON applications(resume_id)",
            "CREATE INDEX IF NOT EXISTS idx_resumes_file_hash ON resumes(file_hash)",
        ),
    )

