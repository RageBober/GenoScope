"""Reports routes (stub implementation)."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from bioforge.api.deps import CurrentActiveUser


router = APIRouter(prefix="/reports", tags=["reports"])


class ReportCreate(BaseModel):
    """Schema for creating a report."""

    name: str
    template: str = "standard"
    analysis_ids: list[int] = []
    sections: dict = {}
    format: Literal["pdf", "html", "json"] = "pdf"


class ReportResponse(BaseModel):
    """Report response schema."""

    id: int
    name: str
    template: str
    format: str
    status: str
    created_at: datetime
    download_url: str | None = None


class ReportShareRequest(BaseModel):
    """Schema for sharing a report."""

    emails: list[str]


@router.post("/generate", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
async def generate_report(
    data: ReportCreate,
    user: CurrentActiveUser,
) -> ReportResponse:
    """
    Generate a new report.

    Note: This is a stub implementation. Report generation is not implemented yet.
    """
    # TODO: Implement report generation
    return ReportResponse(
        id=1,
        name=data.name,
        template=data.template,
        format=data.format,
        status="pending",
        created_at=datetime.utcnow(),
        download_url=None,
    )


@router.get("", response_model=list[ReportResponse])
async def list_reports(
    user: CurrentActiveUser,
) -> list[ReportResponse]:
    """
    List all reports for the current user.

    Note: This is a stub implementation. Returns empty list.
    """
    # TODO: Implement report listing from database
    return []


@router.get("/{report_id}", response_model=ReportResponse)
async def get_report(
    report_id: int,
    user: CurrentActiveUser,
) -> ReportResponse:
    """
    Get report details.

    Note: This is a stub implementation.
    """
    # TODO: Implement report retrieval
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Report not found. Report generation is not yet implemented.",
    )


@router.get("/{report_id}/download")
async def download_report(
    report_id: int,
    user: CurrentActiveUser,
):
    """
    Download report PDF.

    Note: This is a stub implementation.
    """
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Report not found. Report generation is not yet implemented.",
    )


@router.post("/{report_id}/share")
async def share_report(
    report_id: int,
    data: ReportShareRequest,
    user: CurrentActiveUser,
) -> dict:
    """
    Share report via email.

    Note: This is a stub implementation.
    """
    # TODO: Implement report sharing
    return {
        "status": "pending",
        "message": "Report sharing is not yet implemented.",
        "emails": data.emails,
    }


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_report(
    report_id: int,
    user: CurrentActiveUser,
):
    """
    Delete a report.

    Note: This is a stub implementation.
    """
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Report not found. Report generation is not yet implemented.",
    )
