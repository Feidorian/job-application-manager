"""Resume routes"""

import base64
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile

from backend.schemas import ResumeDetailResponse, ResumeListResponse, ResumeResponse, ResumeUpdateRequest
from backend.services.resume_service import ResumeService

router = APIRouter()


def resume_to_response(resume) -> ResumeResponse:
    """Convert Resume model to API response"""
    return ResumeResponse(
        id=resume.id,
        label=resume.label,
        version=resume.version,
        description=resume.description,
        file_hash=resume.file_hash,
        extracted_text=resume.extracted_text,
        structured_content=resume.structured_content,
        created_at=resume.created_at,
        updated_at=resume.updated_at,
    )


@router.post("", response_model=ResumeResponse, status_code=201)
async def create_resume(
    label: str = Form(...),
    version: Optional[int] = Form(None),
    description: Optional[str] = Form(None),
    file: UploadFile = File(...),
):
    """Create a new resume"""
    if not label.strip():
        raise HTTPException(status_code=400, detail="Label cannot be empty")
    if version is not None and version < 1:
        raise HTTPException(status_code=400, detail="Version must be >= 1")
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    pdf_blob = await file.read()
    if not pdf_blob:
        raise HTTPException(status_code=400, detail="Uploaded PDF is empty")

    service = ResumeService()
    try:
        resume = service.create(
            label=label,
            version=version,
            description=description,
            pdf_blob=pdf_blob,
        )
        return resume_to_response(resume)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.get("", response_model=ResumeListResponse)
def list_resumes():
    """List all resumes"""
    service = ResumeService()
    resumes = service.list()
    return ResumeListResponse(
        resumes=[resume_to_response(resume) for resume in resumes],
        total=len(resumes),
    )


@router.get("/{resume_id}", response_model=ResumeDetailResponse)
def get_resume(
    resume_id: int,
    include_blob: bool = Query(False),
):
    """Get a resume by ID"""
    service = ResumeService()
    resume = service.get(resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail=f"Resume #{resume_id} not found")

    pdf_data = None
    if include_blob and resume.pdf_blob is not None:
        pdf_data = base64.b64encode(resume.pdf_blob).decode("utf-8")

    return ResumeDetailResponse(
        id=resume.id,
        label=resume.label,
        version=resume.version,
        description=resume.description,
        file_hash=resume.file_hash,
        extracted_text=resume.extracted_text,
        structured_content=resume.structured_content,
        created_at=resume.created_at,
        updated_at=resume.updated_at,
        pdf_data=pdf_data,
    )


@router.put("/{resume_id}", response_model=ResumeResponse)
def update_resume(resume_id: int, data: ResumeUpdateRequest):
    """Update resume metadata"""
    if data.version is not None and data.version < 1:
        raise HTTPException(status_code=400, detail="Version must be >= 1")

    service = ResumeService()
    updated = service.update(
        resume_id=resume_id,
        label=data.label,
        version=data.version,
        description=data.description,
    )
    if not updated:
        raise HTTPException(status_code=404, detail=f"Resume #{resume_id} not found")
    return resume_to_response(updated)


@router.delete("/{resume_id}", status_code=204)
def delete_resume(resume_id: int):
    """Delete a resume"""
    service = ResumeService()
    success, message = service.delete(resume_id)
    if not success:
        if "not found" in message:
            raise HTTPException(status_code=404, detail=message)
        raise HTTPException(status_code=409, detail=message)
