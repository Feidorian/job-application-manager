"""Service layer for resume operations"""

from __future__ import annotations

import hashlib
from typing import Optional

from backend.db.tables.resume_table import ResumeTable
from backend.models import Resume


class ResumeService:
    """Business logic for resume operations"""

    def __init__(self):
        self.table = ResumeTable()

    def create(
        self,
        label: str,
        version: Optional[int],
        description: Optional[str],
        pdf_blob: bytes,
    ) -> Resume:
        """Create a new resume record with server-assigned version."""
        file_hash = hashlib.sha256(pdf_blob).hexdigest()
        existing = self.table.get_by_hash(file_hash)
        if existing:
            raise ValueError("Resume already exists (duplicate file hash)")

        cleaned_label = label.strip()
        if not cleaned_label:
            raise ValueError("Label cannot be empty")

        latest_version = self.table.get_latest_version_for_label(cleaned_label)
        next_version = (latest_version + 1) if latest_version is not None else 1

        return self.table.create(
            label=cleaned_label,
            version=next_version,
            description=description,
            pdf_blob=pdf_blob,
            file_hash=file_hash,
            extracted_text=None,
            structured_content=None,
        )

    def get(self, resume_id: int) -> Optional[Resume]:
        """Get a resume by ID"""
        return self.table.get_by_id(resume_id)

    def list(self) -> list[Resume]:
        """List all resumes"""
        return self.table.list_all()

    def update(
        self,
        resume_id: int,
        label: Optional[str] = None,
        version: Optional[int] = None,
        description: Optional[str] = None,
    ) -> Optional[Resume]:
        """Update resume metadata"""
        return self.table.update(
            resume_id=resume_id,
            label=label,
            version=version,
            description=description,
        )

    def delete(self, resume_id: int) -> tuple[bool, str]:
        """Delete a resume if not linked to applications"""
        existing = self.table.get_by_id(resume_id)
        if not existing:
            return False, f"Resume #{resume_id} not found"

        linked_count = self.table.count_application_references(resume_id)
        if linked_count > 0:
            return False, f"Cannot delete resume #{resume_id}: linked to {linked_count} application(s)"

        if self.table.delete(resume_id):
            return True, f"Resume #{resume_id} deleted"
        return False, f"Failed to delete resume #{resume_id}"
