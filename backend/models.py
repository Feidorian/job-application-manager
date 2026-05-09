"""Pydantic models for JAM"""

from datetime import date, datetime
from typing import Optional, Any, Annotated

from pydantic import BaseModel, Field, StringConstraints

from backend.constants.enums import ApplicationStatus, GoalType, WorkLocation

NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Company(BaseModel):
    """Represents a company"""

    id: Optional[int] = None
    name: NonEmptyStr
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class CompanyAlias(BaseModel):
    """Represents an alias for a company"""

    id: Optional[int] = None
    company_id: int
    alias: str


class BannedCompany(BaseModel):
    """Represents a banned/scammy company"""

    id: Optional[int] = None
    name: NonEmptyStr
    reason: Optional[str] = None
    created_at: Optional[datetime] = None


class BannedSource(BaseModel):
    """Represents a banned platform/source"""

    id: Optional[int] = None
    name: NonEmptyStr
    reason: Optional[str] = None
    created_at: Optional[datetime] = None


class Application(BaseModel):
    """Represents a job application"""

    id: Optional[int] = None
    company_id: int
    company_name_raw: NonEmptyStr  # Original user input, preserved as-is
    position: NonEmptyStr
    applied_at: date = Field(default_factory=date.today)
    source: Optional[str] = None
    url: Optional[str] = None
    notes: Optional[str] = None
    resume_id: Optional[int] = None
    work_location: Optional[WorkLocation] = None
    location_address: Optional[str] = None  # City/address for hybrid/onsite jobs
    is_deleted: bool = False
    deleted_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    # Optional joined data from other tables
    company_name: Optional[str] = None  # Canonical company name from join
    current_status: Optional[ApplicationStatus] = None  # Latest status from application_events
    status_updated_at: Optional[datetime] = None  # Timestamp of latest status change


class ApplicationEvent(BaseModel):
    """Tracks status changes for an application"""

    id: Optional[int] = None
    application_id: int
    from_status: Optional[ApplicationStatus] = None
    to_status: ApplicationStatus
    timestamp: datetime = Field(default_factory=datetime.now)
    notes: Optional[str] = None


class Goal(BaseModel):
    """Represents an application goal"""

    id: Optional[int] = None
    goal_type: GoalType
    target_count: int
    period_start: date
    period_end: date
    created_at: Optional[datetime] = None


class ApplicationCreate(BaseModel):
    """Input model for creating an application"""

    company_name: NonEmptyStr
    position: NonEmptyStr
    applied_at: date = Field(default_factory=date.today)
    source: Optional[str] = None
    url: Optional[str] = None
    notes: Optional[str] = None
    resume_id: Optional[int] = None
    work_location: Optional[WorkLocation] = None
    location_address: Optional[str] = None  # City/address for hybrid/onsite jobs
    initial_status: ApplicationStatus = ApplicationStatus.APPLIED  # Initial status for event


class ApplicationUpdate(BaseModel):
    """Input model for updating an application (metadata only, not status)"""

    company_name: Optional[NonEmptyStr] = None  # Changing company will cleanup orphaned companies
    position: Optional[NonEmptyStr] = None
    source: Optional[str] = None
    url: Optional[str] = None
    notes: Optional[str] = None
    resume_id: Optional[int] = None
    work_location: Optional[WorkLocation] = None
    location_address: Optional[str] = None  # City/address for hybrid/onsite jobs


class StatusChange(BaseModel):
    """Input model for changing application status"""

    new_status: ApplicationStatus
    notes: Optional[str] = None


class Note(BaseModel):
    """Represents a note attached to an application"""

    id: Optional[int] = None
    application_id: int
    content: NonEmptyStr
    created_at: Optional[datetime] = None


class ApplicationFile(BaseModel):
    """Represents a file attached to an application"""

    id: Optional[int] = None
    application_id: int
    filename: str
    mime_type: str
    file_size: int
    file_data: Optional[bytes] = None  # Only populated when fetching single file
    created_at: Optional[datetime] = None

    class Config:
        # Allow bytes field
        arbitrary_types_allowed = True


class Config(BaseModel):
    """Represents a user configuration setting"""

    key: str
    value: str
    updated_at: Optional[datetime] = None


class Resume(BaseModel):
    """Represents a stored resume"""

    id: Optional[int] = None
    label: str
    version: int
    description: Optional[str] = None
    pdf_blob: bytes
    file_hash: str
    extracted_text: Optional[str] = None
    structured_content: Optional[dict[str, Any]] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

