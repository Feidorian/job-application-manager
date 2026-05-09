"""Add indexes for initial schema tables."""

from sqlite3 import Cursor

from backend.db.migrations.helpers import execute_statements

version = 2
name = "add_core_indexes"


def upgrade(cursor: Cursor) -> None:
    execute_statements(
        cursor,
        (
            "CREATE INDEX IF NOT EXISTS idx_applications_company_id ON applications(company_id)",
            "CREATE INDEX IF NOT EXISTS idx_applications_applied_at ON applications(applied_at)",
            "CREATE INDEX IF NOT EXISTS idx_applications_is_deleted ON applications(is_deleted)",
            "CREATE INDEX IF NOT EXISTS idx_applications_work_location ON applications(work_location)",
            "CREATE INDEX IF NOT EXISTS idx_application_events_application_id ON application_events(application_id)",
            "CREATE INDEX IF NOT EXISTS idx_application_events_timestamp ON application_events(application_id, timestamp DESC)",
            "CREATE INDEX IF NOT EXISTS idx_application_notes_application_id ON application_notes(application_id)",
            "CREATE INDEX IF NOT EXISTS idx_company_aliases_company_id ON company_aliases(company_id)",
            "CREATE INDEX IF NOT EXISTS idx_company_aliases_alias ON company_aliases(alias)",
            "CREATE INDEX IF NOT EXISTS idx_goals_period ON goals(period_start, period_end)",
            "CREATE INDEX IF NOT EXISTS idx_banned_companies_name ON banned_companies(name)",
        ),
    )

