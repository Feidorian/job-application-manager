"""Enforce non-empty checks for required company/application text fields."""

from sqlite3 import Cursor

version = 15
name = "enforce_non_empty_required_fields"


def _normalize_company_names(cursor: Cursor) -> None:
    company_placeholder = "[REQUIRED: UPDATE COMPANY NAME]"
    cursor.execute("SELECT id, name FROM companies ORDER BY id")
    rows = cursor.fetchall()

    normalized_names: set[str] = set()
    for row in rows:
        company_id = row["id"]
        original_name = row["name"] or ""
        base_name = original_name.strip()
        if not base_name:
            base_name = f"{company_placeholder} #{company_id}"

        candidate_name = base_name
        if candidate_name.lower() in normalized_names:
            candidate_name = f"{base_name} #{company_id}"
            suffix = 2
            while candidate_name.lower() in normalized_names:
                candidate_name = f"{base_name} ({suffix})"
                suffix += 1

        normalized_names.add(candidate_name.lower())
        if candidate_name != original_name:
            cursor.execute(
                "UPDATE companies SET name = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (candidate_name, company_id),
            )


def _normalize_application_text_fields(cursor: Cursor) -> None:
    company_placeholder = "[REQUIRED: UPDATE COMPANY NAME]"
    position_placeholder = "[REQUIRED: UPDATE POSITION]"
    cursor.execute("UPDATE applications SET company_name_raw = trim(company_name_raw)")
    cursor.execute("UPDATE applications SET position = trim(position)")
    cursor.execute(
        """
        UPDATE applications
        SET company_name_raw = ?
        WHERE company_name_raw IS NULL OR length(trim(company_name_raw)) = 0
        """,
        (company_placeholder,),
    )
    cursor.execute(
        """
        UPDATE applications
        SET position = ?
        WHERE position IS NULL OR length(trim(position)) = 0
        """,
        (position_placeholder,),
    )


def _rebuild_companies_if_needed(cursor: Cursor) -> None:
    cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='companies'")
    row = cursor.fetchone()
    companies_sql = ((row["sql"] if row else "") or "").lower()
    if "trim(name)) > 0" in companies_sql:
        return

    cursor.executescript(
        """
        CREATE TABLE companies_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE CHECK (length(trim(name)) > 0),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        INSERT INTO companies_new (id, name, created_at, updated_at)
        SELECT id, name, created_at, updated_at
        FROM companies;

        DROP TABLE companies;
        ALTER TABLE companies_new RENAME TO companies;
        """
    )


def _rebuild_applications_if_needed(cursor: Cursor) -> None:
    cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='applications'")
    row = cursor.fetchone()
    applications_sql = ((row["sql"] if row else "") or "").lower()
    has_company_check = "trim(company_name_raw)) > 0" in applications_sql
    has_position_check = "trim(position)) > 0" in applications_sql
    if has_company_check and has_position_check:
        return

    cursor.executescript(
        """
        CREATE TABLE applications_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id INTEGER NOT NULL,
            company_name_raw TEXT NOT NULL CHECK (length(trim(company_name_raw)) > 0),
            position TEXT NOT NULL CHECK (length(trim(position)) > 0),
            applied_at DATE NOT NULL,
            source TEXT,
            url TEXT,
            notes TEXT,
            resume_id INTEGER,
            work_location TEXT,
            location_address TEXT,
            is_deleted INTEGER NOT NULL DEFAULT 0,
            deleted_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE RESTRICT,
            FOREIGN KEY (resume_id) REFERENCES resumes(id) ON DELETE RESTRICT
        );

        INSERT INTO applications_new
        (id, company_id, company_name_raw, position, applied_at, source, url, notes,
         resume_id, work_location, location_address, is_deleted, deleted_at, created_at, updated_at)
        SELECT id, company_id, company_name_raw, position, applied_at, source, url, notes,
               resume_id, work_location, location_address, is_deleted, deleted_at, created_at, updated_at
        FROM applications;

        DROP TABLE applications;
        ALTER TABLE applications_new RENAME TO applications;
        """
    )


def upgrade(cursor: Cursor) -> None:
    _normalize_company_names(cursor)
    _normalize_application_text_fields(cursor)
    _rebuild_companies_if_needed(cursor)
    _rebuild_applications_if_needed(cursor)

