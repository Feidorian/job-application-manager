"""Migration discovery, validation, and execution."""

from __future__ import annotations

import importlib
import inspect
import re
from dataclasses import dataclass
from pathlib import Path
from sqlite3 import Cursor
from types import ModuleType
from typing import Any, Callable

from backend.db.connection import get_cursor

DEFAULT_MIGRATIONS_PACKAGE = "backend.db.migrations"
MIGRATION_FILENAME_PATTERN = re.compile(r"^m(\d{4})_[a-z0-9_]+\.py$")


class MigrationValidationError(RuntimeError):
    """Raised when migration files fail preflight validation."""


@dataclass(frozen=True)
class Migration:
    """Validated migration metadata."""

    version: int
    name: str
    module_name: str
    upgrade: Callable[[Cursor], None]


def _list_migration_files(migrations_package: str) -> list[Path]:
    package = importlib.import_module(migrations_package)
    package_path = Path(package.__file__).parent
    return sorted(path for path in package_path.iterdir() if path.name.startswith("m") and path.suffix == ".py")


def _validate_upgrade_signature(module_name: str, func: Any) -> list[str]:
    errors: list[str] = []
    if not callable(func):
        return [f"{module_name}: upgrade must be callable"]

    signature = inspect.signature(func)
    params = list(signature.parameters.values())
    if len(params) != 1:
        errors.append(f"{module_name}: upgrade must accept exactly one argument: cursor")
        return errors

    param = params[0]
    if param.kind not in (
        inspect.Parameter.POSITIONAL_ONLY,
        inspect.Parameter.POSITIONAL_OR_KEYWORD,
    ):
        errors.append(f"{module_name}: upgrade cursor argument must be positional")
    return errors


def load_migrations(migrations_package: str = DEFAULT_MIGRATIONS_PACKAGE) -> list[Migration]:
    """Discover and validate migrations before execution."""
    importlib.invalidate_caches()
    files = _list_migration_files(migrations_package)
    errors: list[str] = []
    seen_versions: dict[int, str] = {}
    loaded: list[Migration] = []

    for file_path in files:
        match = MIGRATION_FILENAME_PATTERN.match(file_path.name)
        if not match:
            errors.append(
                f"{file_path.name}: invalid filename. Expected mNNNN_description.py"
            )
            continue

        file_version = int(match.group(1))
        module_name = f"{migrations_package}.{file_path.stem}"
        try:
            module = importlib.import_module(module_name)
        except Exception as exc:  # pragma: no cover - exercised by validation tests
            errors.append(f"{file_path.name}: failed to import migration module ({exc})")
            continue
        version, name, upgrade, module_errors = _validate_module(
            module_name=module_name,
            file_path=file_path,
            file_version=file_version,
            module=module,
        )
        errors.extend(module_errors)
        if module_errors:
            continue

        if version in seen_versions:
            errors.append(
                f"{file_path.name}: duplicate version {version} already defined by {seen_versions[version]}"
            )
            continue

        seen_versions[version] = file_path.name
        loaded.append(Migration(version=version, name=name, module_name=module_name, upgrade=upgrade))

    loaded.sort(key=lambda migration: migration.version)

    expected_version = 1
    for migration in loaded:
        if migration.version != expected_version:
            errors.append(
                f"Missing migration version {expected_version:04d} before {migration.module_name}"
            )
            expected_version = migration.version + 1
        else:
            expected_version += 1

    if errors:
        details = "\n".join(f"- {entry}" for entry in errors)
        raise MigrationValidationError(
            "Migration format validation failed. Backend startup aborted.\n"
            f"{details}"
        )

    return loaded


def _validate_module(
    module_name: str,
    file_path: Path,
    file_version: int,
    module: ModuleType,
) -> tuple[int, str, Callable[[Cursor], None], list[str]]:
    errors: list[str] = []
    version = getattr(module, "version", None)
    name = getattr(module, "name", None)
    upgrade = getattr(module, "upgrade", None)

    if not isinstance(version, int) or version <= 0:
        errors.append(f"{file_path.name}: module attribute 'version' must be a positive int")
    if version != file_version:
        errors.append(
            f"{file_path.name}: module version {version!r} does not match filename version {file_version}"
        )
    if not isinstance(name, str) or not name.strip():
        errors.append(f"{file_path.name}: module attribute 'name' must be a non-empty string")
    errors.extend(_validate_upgrade_signature(file_path.name, upgrade))
    return version, name, upgrade, errors


def _ensure_schema_version_table(cursor: Cursor) -> None:
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_version (
            version INTEGER PRIMARY KEY
        )
        """
    )


def _read_schema_version(cursor: Cursor) -> int:
    _ensure_schema_version_table(cursor)
    cursor.execute("SELECT version FROM schema_version LIMIT 1")
    row = cursor.fetchone()
    return row["version"] if row else 0


def _write_schema_version(cursor: Cursor, version: int) -> None:
    cursor.execute("SELECT version FROM schema_version LIMIT 1")
    row = cursor.fetchone()
    if row is None:
        cursor.execute("INSERT INTO schema_version (version) VALUES (?)", (version,))
    else:
        cursor.execute("UPDATE schema_version SET version = ?", (version,))


def run_pending_migrations(migrations_package: str = DEFAULT_MIGRATIONS_PACKAGE) -> int:
    """Run all pending migrations and return resulting schema version."""
    migrations = load_migrations(migrations_package=migrations_package)
    latest_version = migrations[-1].version if migrations else 0

    with get_cursor() as (_, cursor):
        current_version = _read_schema_version(cursor)
        if current_version > latest_version:
            raise RuntimeError(
                f"Database version {current_version} is newer than application schema {latest_version}."
            )

        cursor.execute("PRAGMA foreign_keys = OFF")
        try:
            for migration in migrations:
                if migration.version <= current_version:
                    continue
                migration.upgrade(cursor)
                _write_schema_version(cursor, migration.version)
                current_version = migration.version
        finally:
            cursor.execute("PRAGMA foreign_keys = ON")

    return latest_version


def get_schema_version() -> int:
    """Return the current database schema version."""
    with get_cursor() as (_, cursor):
        return _read_schema_version(cursor)

