"""Shared helpers for SQLite migrations."""

from __future__ import annotations

from sqlite3 import Cursor


def table_exists(cursor: Cursor, table_name: str) -> bool:
    """Return True when a table exists in sqlite_master."""
    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name = ?",
        (table_name,),
    )
    return cursor.fetchone() is not None


def column_names(cursor: Cursor, table_name: str) -> set[str]:
    """Return column names for a table (empty set if table missing)."""
    cursor.execute(f"PRAGMA table_info({table_name})")
    return {row["name"] for row in cursor.fetchall()}


def execute_statements(cursor: Cursor, statements: tuple[str, ...]) -> None:
    """Execute each SQL statement in order."""
    for statement in statements:
        cursor.execute(statement)

