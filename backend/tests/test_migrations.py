"""Migration system tests."""

from __future__ import annotations

import importlib
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

from backend.db.migration_runner import MigrationValidationError, load_migrations
from backend.db.db import get_schema_version, init_db


class MigrationSystemTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.previous_data_dir = os.environ.get("JAM_DATA_DIR")
        os.environ["JAM_DATA_DIR"] = self.temp_dir.name
        self.db_path = Path(self.temp_dir.name) / "jam.db"

    def tearDown(self) -> None:
        if self.previous_data_dir is None:
            os.environ.pop("JAM_DATA_DIR", None)
        else:
            os.environ["JAM_DATA_DIR"] = self.previous_data_dir
        self.temp_dir.cleanup()

    def test_fresh_db_runs_all_migrations_and_is_idempotent(self) -> None:
        init_db()
        init_db()

        self.assertEqual(get_schema_version(), 15)
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            columns = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(applications)").fetchall()
            }
            self.assertIn("location_address", columns)
            self.assertIn("resume_id", columns)
            self.assertNotIn("status", columns)

    def test_legacy_database_upgrades_incrementally(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript(
                """
                CREATE TABLE companies (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE applications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    company_id INTEGER NOT NULL,
                    company_name_raw TEXT NOT NULL,
                    position TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'applied',
                    applied_at DATE NOT NULL,
                    source TEXT,
                    url TEXT,
                    notes TEXT,
                    work_location TEXT,
                    location_address TEXT,
                    is_deleted INTEGER NOT NULL DEFAULT 0,
                    deleted_at TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE RESTRICT
                );
                CREATE TABLE application_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    application_id INTEGER NOT NULL,
                    from_status TEXT,
                    to_status TEXT NOT NULL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    notes TEXT,
                    FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
                );
                """
            )
            conn.execute(
                "INSERT INTO companies (id, name) VALUES (1, ?)",
                ("   ",),
            )
            conn.execute(
                """
                INSERT INTO applications
                (id, company_id, company_name_raw, position, status, applied_at, created_at)
                VALUES (1, 1, ?, ?, 'interview', '2024-01-01', '2024-01-01 00:00:00')
                """,
                ("", ""),
            )
            conn.commit()

        init_db()

        self.assertEqual(get_schema_version(), 15)
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            app_columns = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(applications)").fetchall()
            }
            self.assertNotIn("status", app_columns)
            self.assertIn("resume_id", app_columns)

            latest_event = conn.execute(
                """
                SELECT to_status
                FROM application_events
                WHERE application_id = 1
                ORDER BY id DESC
                LIMIT 1
                """
            ).fetchone()
            self.assertIsNotNone(latest_event)
            self.assertEqual(latest_event["to_status"], "interview")

            applications_sql = conn.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name='applications'"
            ).fetchone()["sql"]
            self.assertIn("CHECK (length(trim(company_name_raw)) > 0)", applications_sql)
            self.assertIn("CHECK (length(trim(position)) > 0)", applications_sql)

    def test_migration_validation_passes_for_project_migrations(self) -> None:
        migrations = load_migrations()
        self.assertGreaterEqual(len(migrations), 15)
        self.assertEqual(migrations[0].version, 1)
        self.assertEqual(migrations[-1].version, 15)

    def test_migration_validation_fails_for_invalid_migration_package(self) -> None:
        with tempfile.TemporaryDirectory() as package_root:
            package_path = Path(package_root) / "broken_migrations"
            package_path.mkdir(parents=True, exist_ok=True)
            (package_path / "__init__.py").write_text("", encoding="utf-8")
            (package_path / "m1_invalid.py").write_text(
                "version = 1\nname = 'bad'\n\ndef upgrade(cursor):\n    return None\n",
                encoding="utf-8",
            )
            (package_path / "m0001_bad.py").write_text(
                "version = 2\nname = ''\n\ndef upgrade(cursor, extra):\n    return None\n",
                encoding="utf-8",
            )

            sys.path.insert(0, package_root)
            importlib.invalidate_caches()
            try:
                with self.assertRaises(MigrationValidationError) as context:
                    load_migrations("broken_migrations")
                message = str(context.exception)
                self.assertIn("m1_invalid.py: invalid filename", message)
                self.assertIn("m0001_bad.py: module version 2 does not match filename version 1", message)
                self.assertIn("m0001_bad.py: module attribute 'name' must be a non-empty string", message)
                self.assertIn("m0001_bad.py: upgrade must accept exactly one argument: cursor", message)
            finally:
                sys.path.remove(package_root)
                for module_name in list(sys.modules):
                    if module_name == "broken_migrations" or module_name.startswith("broken_migrations."):
                        sys.modules.pop(module_name, None)


if __name__ == "__main__":
    unittest.main()

