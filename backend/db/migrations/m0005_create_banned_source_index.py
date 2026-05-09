"""Create banned company/source support indexes."""

from sqlite3 import Cursor

from backend.db.migrations.helpers import execute_statements

version = 5
name = "create_banned_source_index"


def upgrade(cursor: Cursor) -> None:
    execute_statements(
        cursor,
        (
            "CREATE INDEX IF NOT EXISTS idx_banned_companies_name ON banned_companies(name)",
            "CREATE INDEX IF NOT EXISTS idx_application_notes_application_id ON application_notes(application_id)",
            "CREATE INDEX IF NOT EXISTS idx_company_aliases_alias ON company_aliases(alias)",
            "CREATE INDEX IF NOT EXISTS idx_company_aliases_company_id ON company_aliases(company_id)",
        ),
    )

