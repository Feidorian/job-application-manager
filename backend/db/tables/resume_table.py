"""Table operations for resumes database"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Optional, Any

from backend.db.connection import get_cursor
from backend.models import Resume


class ResumeTable:
    """Database operations for resumes"""

    def get_latest_version_for_label(self, label: str) -> Optional[int]:
        """Get highest version for a label (case-insensitive, trimmed)."""
        normalized_label = label.strip()
        if not normalized_label:
            return None

        with get_cursor() as (conn, cursor):
            cursor.execute(
                """
                SELECT MAX(version) AS latest_version
                FROM resumes
                WHERE LOWER(TRIM(label)) = LOWER(?)
                """,
                (normalized_label,),
            )
            row = cursor.fetchone()
            if not row or row["latest_version"] is None:
                return None
            return int(row["latest_version"])

    def create(
        self,
        label: str,
        version: int,
        description: Optional[str],
        pdf_blob: bytes,
        file_hash: str,
        extracted_text: Optional[str] = None,
        structured_content: Optional[dict[str, Any]] = None,
    ) -> Resume:
        """Create a resume record"""
        clean_label = label.strip()
        clean_description = description.strip() if description else None
        now = datetime.now()
        structured_json = json.dumps(structured_content) if structured_content is not None else None

        with get_cursor() as (conn, cursor):
            cursor.execute(
                """
                INSERT INTO resumes
                (label, version, description, pdf_blob, file_hash, extracted_text, structured_content, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    clean_label,
                    version,
                    clean_description,
                    pdf_blob,
                    file_hash,
                    extracted_text,
                    structured_json,
                    now,
                    now,
                )
            )
            resume_id = cursor.lastrowid
            return Resume(
                id=resume_id,
                label=clean_label,
                version=version,
                description=clean_description,
                pdf_blob=pdf_blob,
                file_hash=file_hash,
                extracted_text=extracted_text,
                structured_content=structured_content,
                created_at=now,
                updated_at=now,
            )

    def get_by_hash(self, file_hash: str) -> Optional[Resume]:
        """Get a resume by file hash"""
        with get_cursor() as (conn, cursor):
            cursor.execute("SELECT * FROM resumes WHERE file_hash = ?", (file_hash,))
            row = cursor.fetchone()
            if not row:
                return None
            return self._row_to_resume(dict(row))

    def get_by_id(self, resume_id: int) -> Optional[Resume]:
        """Get a resume by ID"""
        with get_cursor() as (conn, cursor):
            cursor.execute("SELECT * FROM resumes WHERE id = ?", (resume_id,))
            row = cursor.fetchone()
            if not row:
                return None
            return self._row_to_resume(dict(row))

    def list_all(self) -> list[Resume]:
        """List all resumes ordered by most recently updated"""
        with get_cursor() as (conn, cursor):
            cursor.execute(
                """
                SELECT * FROM resumes
                ORDER BY updated_at DESC, id DESC
                """
            )
            return [self._row_to_resume(dict(row)) for row in cursor.fetchall()]

    def update(
        self,
        resume_id: int,
        label: Optional[str] = None,
        version: Optional[int] = None,
        description: Optional[str] = None,
    ) -> Optional[Resume]:
        """Update resume metadata fields"""
        existing = self.get_by_id(resume_id)
        if not existing:
            return None

        updates = ["updated_at = ?"]
        params: list[Any] = [datetime.now()]

        if label is not None:
            updates.append("label = ?")
            params.append(label.strip())

        if version is not None:
            updates.append("version = ?")
            params.append(version)

        if description is not None:
            updates.append("description = ?")
            params.append(description.strip() if description else None)

        params.append(resume_id)

        with get_cursor() as (conn, cursor):
            cursor.execute(
                f"UPDATE resumes SET {', '.join(updates)} WHERE id = ?",
                params
            )

        return self.get_by_id(resume_id)

    def delete(self, resume_id: int) -> bool:
        """Delete a resume by ID"""
        with get_cursor() as (conn, cursor):
            cursor.execute("DELETE FROM resumes WHERE id = ?", (resume_id,))
            return cursor.rowcount > 0

    def count_application_references(self, resume_id: int) -> int:
        """Count applications referencing this resume"""
        with get_cursor() as (conn, cursor):
            cursor.execute(
                "SELECT COUNT(*) AS count FROM applications WHERE resume_id = ?",
                (resume_id,)
            )
            row = cursor.fetchone()
            return row["count"] if row else 0

    def _row_to_resume(self, data: dict[str, Any]) -> Resume:
        structured_content = None
        raw_structured = data.get("structured_content")
        if raw_structured:
            try:
                structured_content = json.loads(raw_structured)
            except json.JSONDecodeError:
                structured_content = None

        return Resume(
            id=data["id"],
            label=data["label"],
            version=data["version"],
            description=data.get("description"),
            pdf_blob=data.get("pdf_blob"),
            file_hash=data["file_hash"],
            extracted_text=data.get("extracted_text"),
            structured_content=structured_content,
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at"),
        )
