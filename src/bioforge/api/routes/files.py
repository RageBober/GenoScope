"""File management routes."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from pydantic import BaseModel

from bioforge.api.deps import CurrentActiveUser, SettingsDep
from bioforge.core.logging import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/files", tags=["files"])


class FileUploadResponse(BaseModel):
    """Response for file upload."""

    status: str
    filename: str
    path: str
    size: int
    file_type: str


class FileInfo(BaseModel):
    """File information."""

    name: str
    path: str
    size: int
    modified: float
    file_type: str


class FileListResponse(BaseModel):
    """Response for file listing."""

    files: list[FileInfo]


def detect_file_type(filename: str) -> str:
    """Detect file type from filename."""
    lower_name = filename.lower()
    if lower_name.endswith((".vcf", ".vcf.gz")):
        return "vcf"
    if lower_name.endswith((".fastq", ".fastq.gz", ".fq", ".fq.gz")):
        return "fastq"
    if lower_name.endswith((".bam", ".cram")):
        return "alignment"
    if lower_name.endswith((".fa", ".fasta", ".fa.gz", ".fasta.gz")):
        return "reference"
    if lower_name.endswith((".bed", ".bed.gz")):
        return "bed"
    if lower_name.endswith((".gff", ".gff3", ".gtf")):
        return "annotation"
    return "unknown"


def validate_filename(filename: str) -> bool:
    """Validate filename for security."""
    # Prevent path traversal
    if ".." in filename or filename.startswith("/") or filename.startswith("\\"):
        return False
    # Only allow safe characters
    safe_chars = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-")
    return all(c in safe_chars for c in filename.replace(" ", "_"))


@router.post("/upload", response_model=FileUploadResponse)
async def upload_file(
    settings: SettingsDep,
    user: CurrentActiveUser,
    file: Annotated[UploadFile, File(description="File to upload")],
) -> FileUploadResponse:
    """
    Upload a file.

    Supports VCF, FASTQ, BAM, FASTA, BED, GFF/GTF formats.
    Files are stored in the user's upload directory.
    """
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required",
        )

    # Sanitize filename
    safe_filename = file.filename.replace(" ", "_")
    if not validate_filename(safe_filename):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename. Use only alphanumeric characters, dots, underscores, and hyphens.",
        )

    # Detect file type
    file_type = detect_file_type(safe_filename)

    # Create user-specific upload directory
    upload_dir = Path(settings.storage.upload_dir) / f"user_{user.id}"
    upload_dir.mkdir(parents=True, exist_ok=True)

    # Generate unique filename if exists
    file_path = upload_dir / safe_filename
    counter = 1
    while file_path.exists():
        name_parts = safe_filename.rsplit(".", 1)
        if len(name_parts) == 2:
            new_name = f"{name_parts[0]}_{counter}.{name_parts[1]}"
        else:
            new_name = f"{safe_filename}_{counter}"
        file_path = upload_dir / new_name
        counter += 1

    # Write file
    try:
        content = await file.read()
        file_path.write_bytes(content)
        file_size = len(content)
    except Exception as e:
        logger.error("File upload failed", error=str(e), filename=safe_filename)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save file",
        ) from e

    logger.info(
        "File uploaded",
        filename=file_path.name,
        size=file_size,
        type=file_type,
        user_id=user.id,
    )

    return FileUploadResponse(
        status="success",
        filename=file_path.name,
        path=str(file_path),
        size=file_size,
        file_type=file_type,
    )


@router.get("", response_model=FileListResponse)
async def list_files(
    settings: SettingsDep,
    user: CurrentActiveUser,
) -> FileListResponse:
    """List all files uploaded by the current user."""
    upload_dir = Path(settings.storage.upload_dir) / f"user_{user.id}"

    if not upload_dir.exists():
        return FileListResponse(files=[])

    files = []
    for file_path in upload_dir.iterdir():
        if file_path.is_file():
            stat = file_path.stat()
            files.append(
                FileInfo(
                    name=file_path.name,
                    path=str(file_path),
                    size=stat.st_size,
                    modified=stat.st_mtime,
                    file_type=detect_file_type(file_path.name),
                )
            )

    # Sort by modification time (newest first)
    files.sort(key=lambda f: f.modified, reverse=True)

    return FileListResponse(files=files)


@router.get("/{filename}")
async def get_file_info(
    filename: str,
    settings: SettingsDep,
    user: CurrentActiveUser,
) -> FileInfo:
    """Get information about a specific file."""
    if not validate_filename(filename):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename",
        )

    upload_dir = Path(settings.storage.upload_dir) / f"user_{user.id}"
    file_path = upload_dir / filename

    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )

    stat = file_path.stat()
    return FileInfo(
        name=file_path.name,
        path=str(file_path),
        size=stat.st_size,
        modified=stat.st_mtime,
        file_type=detect_file_type(file_path.name),
    )


@router.delete("/{filename}")
async def delete_file(
    filename: str,
    settings: SettingsDep,
    user: CurrentActiveUser,
) -> dict:
    """Delete a file."""
    if not validate_filename(filename):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename",
        )

    upload_dir = Path(settings.storage.upload_dir) / f"user_{user.id}"
    file_path = upload_dir / filename

    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )

    try:
        file_path.unlink()
        logger.info("File deleted", filename=filename, user_id=user.id)
        return {"status": "deleted", "filename": filename}
    except Exception as e:
        logger.error("File deletion failed", error=str(e), filename=filename)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete file",
        ) from e
