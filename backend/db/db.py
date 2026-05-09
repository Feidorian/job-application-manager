"""Runtime database entrypoints."""

from backend.db.migration_runner import (
    get_schema_version as get_migration_runner_schema_version,
    run_pending_migrations,
)


def init_db() -> None:
    """Initialize database schema by running validated migrations."""
    run_pending_migrations()


def get_schema_version() -> int:
    """Get the current schema version."""
    return get_migration_runner_schema_version()

