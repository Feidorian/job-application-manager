"""Transition applications.status to event-sourced status tracking."""

from sqlite3 import Cursor

from backend.db.migrations.helpers import column_names, execute_statements

version = 4
name = "event_sourced_status"


def _ensure_unique_event_status(cursor: Cursor) -> None:
    cursor.execute("PRAGMA index_list(application_events)")
    indexes = cursor.fetchall()
    for idx in indexes:
        if idx["unique"] != 1:
            continue
        cursor.execute(f"PRAGMA index_info({idx['name']})")
        idx_columns = {row["name"] for row in cursor.fetchall()}
        if idx_columns == {"application_id", "to_status"}:
            return

    cursor.execute(
        """
        DELETE FROM application_events
        WHERE id NOT IN (
            SELECT MAX(id) FROM application_events GROUP BY application_id, to_status
        )
        """
    )
    cursor.executescript(
        """
        CREATE TABLE application_events_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            application_id INTEGER NOT NULL,
            from_status TEXT,
            to_status TEXT NOT NULL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            notes TEXT,
            FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE,
            UNIQUE(application_id, to_status)
        );

        INSERT INTO application_events_new (id, application_id, from_status, to_status, timestamp, notes)
        SELECT id, application_id, from_status, to_status, timestamp, notes
        FROM application_events;

        DROP TABLE application_events;
        ALTER TABLE application_events_new RENAME TO application_events;
        """
    )


def _rebuild_applications_without_status(cursor: Cursor) -> None:
    cursor.executescript(
        """
        CREATE TABLE applications_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id INTEGER NOT NULL,
            company_name_raw TEXT NOT NULL,
            position TEXT NOT NULL,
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

        INSERT INTO applications_new
        (id, company_id, company_name_raw, position, applied_at, source, url, notes,
         work_location, location_address, is_deleted, deleted_at, created_at, updated_at)
        SELECT id, company_id, company_name_raw, position, applied_at, source, url, notes,
               work_location, location_address, is_deleted, deleted_at, created_at, updated_at
        FROM applications;

        DROP TABLE applications;
        ALTER TABLE applications_new RENAME TO applications;
        """
    )


def upgrade(cursor: Cursor) -> None:
    app_columns = column_names(cursor, "applications")
    if "status" in app_columns:
        cursor.execute(
            """
            SELECT id, status, created_at FROM applications
            WHERE id NOT IN (SELECT DISTINCT application_id FROM application_events)
            """
        )
        for app in cursor.fetchall():
            cursor.execute(
                """
                INSERT INTO application_events (application_id, from_status, to_status, timestamp)
                VALUES (?, NULL, ?, ?)
                """,
                (app["id"], app["status"] or "applied", app["created_at"]),
            )
        _rebuild_applications_without_status(cursor)

    _ensure_unique_event_status(cursor)
    execute_statements(
        cursor,
        (
            "CREATE INDEX IF NOT EXISTS idx_applications_company_id ON applications(company_id)",
            "CREATE INDEX IF NOT EXISTS idx_applications_applied_at ON applications(applied_at)",
            "CREATE INDEX IF NOT EXISTS idx_applications_is_deleted ON applications(is_deleted)",
            "CREATE INDEX IF NOT EXISTS idx_applications_work_location ON applications(work_location)",
            "CREATE INDEX IF NOT EXISTS idx_application_events_application_id ON application_events(application_id)",
            "CREATE INDEX IF NOT EXISTS idx_application_events_timestamp ON application_events(application_id, timestamp DESC)",
        ),
    )

