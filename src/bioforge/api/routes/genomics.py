"""Genomics analysis API routes.

Endpoints for file upload, VCF analysis, variant annotation, and pipeline execution.
"""

import asyncio
from pathlib import Path
from typing import Any

import aiofiles
from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

from bioforge.config import settings
from bioforge.core.logging import get_logger


logger = get_logger(__name__)

router = APIRouter(prefix="/genomics", tags=["genomics"])

# Storage for uploaded files
UPLOAD_DIR = settings.storage.upload_dir
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


class VCFStats(BaseModel):
    """VCF file statistics."""

    total_variants: int = 0
    snps: int = 0
    indels: int = 0
    samples: list[str] = []
    chromosomes: list[str] = []
    file_path: str = ""


class AnnotationRequest(BaseModel):
    """Request for variant annotation."""

    vcf_path: str


class AnnotationResult(BaseModel):
    """Annotation result."""

    variants: list[dict[str, Any]] = []
    clinvar_hits: int = 0
    pathogenic_count: int = 0


class AnalysisRequest(BaseModel):
    """Request to start full analysis pipeline."""

    sample_name: str
    fastq_r1: str
    fastq_r2: str | None = None
    reference: str = "GRCh38"
    pipeline: str = "wgs"  # wgs, wes, targeted


class AnalysisStatus(BaseModel):
    """Analysis job status."""

    job_id: int
    status: str
    progress: int
    message: str
    results: dict[str, Any] | None = None


def parse_vcf_stats(vcf_path: Path) -> VCFStats:
    """Parse VCF file and extract statistics."""
    stats = VCFStats(file_path=str(vcf_path))

    samples = []
    chromosomes = set()
    snps = 0
    indels = 0
    total = 0

    try:
        # Try using bioforge_core for fast parsing
        try:
            import bioforge_core

            vcf_stats = bioforge_core.analyze_vcf(str(vcf_path))
            return VCFStats(
                total_variants=vcf_stats.get("total_variants", 0),
                snps=vcf_stats.get("snps", 0),
                indels=vcf_stats.get("indels", 0),
                samples=vcf_stats.get("samples", []),
                chromosomes=vcf_stats.get("chromosomes", []),
                file_path=str(vcf_path),
            )
        except (ImportError, AttributeError):
            pass

        # Fallback: manual parsing
        import gzip

        open_func = gzip.open if str(vcf_path).endswith(".gz") else open
        mode = "rt" if str(vcf_path).endswith(".gz") else "r"

        with open_func(vcf_path, mode) as f:
            for line in f:
                if line.startswith("##"):
                    continue
                elif line.startswith("#CHROM"):
                    parts = line.strip().split("\t")
                    if len(parts) > 9:
                        samples = parts[9:]
                else:
                    total += 1
                    parts = line.strip().split("\t")
                    if len(parts) >= 5:
                        chrom = parts[0]
                        ref = parts[3]
                        alt = parts[4]
                        chromosomes.add(chrom)

                        # Check if SNP or indel
                        if len(ref) == 1 and len(alt) == 1:
                            snps += 1
                        else:
                            indels += 1

        stats.total_variants = total
        stats.snps = snps
        stats.indels = indels
        stats.samples = samples
        stats.chromosomes = sorted(chromosomes)

    except Exception as e:
        logger.error(f"Error parsing VCF: {e}")

    return stats


@router.post("/upload/vcf")
async def upload_vcf(
    file: UploadFile = File(...),
) -> dict[str, Any]:
    """
    Upload and analyze a VCF file.

    Returns file statistics and saves file for further processing.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    if not (file.filename.endswith(".vcf") or file.filename.endswith(".vcf.gz")):
        raise HTTPException(
            status_code=400, detail="Invalid file type. Please upload a .vcf or .vcf.gz file"
        )

    # Save uploaded file
    file_path = UPLOAD_DIR / file.filename

    try:
        async with aiofiles.open(file_path, "wb") as f:
            content = await file.read()
            await f.write(content)

        logger.info(f"VCF uploaded: {file_path}")

        # Parse VCF statistics (run in thread to avoid blocking - ASYNC230)
        stats = await asyncio.to_thread(parse_vcf_stats, file_path)

        return {
            "status": "success",
            "file": str(file_path),
            "filename": file.filename,
            "size": len(content),
            "statistics": stats.model_dump(),
        }

    except Exception as e:
        logger.error(f"Upload failed: {e}")
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post("/upload/fastq")
async def upload_fastq(
    file: UploadFile = File(...),
) -> dict[str, Any]:
    """Upload a FASTQ file for analysis."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    valid_extensions = (".fastq", ".fastq.gz", ".fq", ".fq.gz")
    if not any(file.filename.endswith(ext) for ext in valid_extensions):
        raise HTTPException(
            status_code=400, detail=f"Invalid file type. Supported: {valid_extensions}"
        )

    file_path = UPLOAD_DIR / file.filename

    try:
        async with aiofiles.open(file_path, "wb") as f:
            content = await file.read()
            await f.write(content)

        logger.info(f"FASTQ uploaded: {file_path}")

        # Get basic stats using bioforge_core if available
        stats = {"file": str(file_path), "size": len(content)}

        try:
            import bioforge_core

            fastq_stats = bioforge_core.fastq_stats(str(file_path))
            stats.update(fastq_stats)
        except (ImportError, AttributeError):
            pass

        return {
            "status": "success",
            "file": str(file_path),
            "filename": file.filename,
            **stats,
        }

    except Exception as e:
        logger.error(f"FASTQ upload failed: {e}")
        raise HTTPException(status_code=500, detail=str(e)) from e


def _parse_vcf_variants(vcf_path: Path) -> list[dict[str, Any]]:
    """Parse VCF file and extract variant positions (sync helper for thread)."""
    import gzip

    open_func = gzip.open if str(vcf_path).endswith(".gz") else open
    mode = "rt" if str(vcf_path).endswith(".gz") else "r"

    variants = []
    with open_func(vcf_path, mode) as f:
        for line in f:
            if line.startswith("#"):
                continue

            parts = line.strip().split("\t")
            if len(parts) < 5:
                continue

            variants.append(
                {
                    "chromosome": parts[0].replace("chr", ""),
                    "position": int(parts[1]),
                    "ref": parts[3],
                    "alt": parts[4].split(",")[0],  # First alt allele
                }
            )

    return variants


@router.post("/annotate")
async def annotate_variants(
    request: AnnotationRequest,
) -> AnnotationResult:
    """
    Annotate variants in a VCF file using ClinVar and other databases.
    """
    vcf_path = Path(request.vcf_path)

    # Check existence in thread to avoid blocking (ASYNC230)
    if not await asyncio.to_thread(vcf_path.exists):
        raise HTTPException(status_code=404, detail="VCF file not found")

    result = AnnotationResult()

    try:
        from bioforge.integrations.clinvar import ClinVarAPI

        clinvar = ClinVarAPI()

        # Parse VCF variants in thread to avoid blocking (ASYNC230)
        raw_variants = await asyncio.to_thread(_parse_vcf_variants, vcf_path)

        variants = []
        for raw in raw_variants:
            chrom = raw["chromosome"]
            pos = raw["position"]
            ref = raw["ref"]
            alt = raw["alt"]

            variant = {
                "chromosome": chrom,
                "position": pos,
                "ref": ref,
                "alt": alt,
                "clinvar": None,
                "pathogenic": False,
            }

            # Query ClinVar (limit to avoid rate limiting)
            if len(variants) < 100:
                try:
                    clinvar_data = await clinvar.search_variant(
                        chromosome=chrom,
                        position=pos,
                        ref=ref,
                        alt=alt,
                    )
                    if clinvar_data:
                        variant["clinvar"] = clinvar_data
                        result.clinvar_hits += 1

                        significance = clinvar_data.get("clinical_significance", "").lower()
                        if "pathogenic" in significance:
                            variant["pathogenic"] = True
                            result.pathogenic_count += 1
                except Exception as e:
                    logger.warning(f"ClinVar query failed for {chrom}:{pos}: {e}")

            variants.append(variant)

        result.variants = variants[:1000]  # Limit response size

        return result

    except Exception as e:
        logger.error(f"Annotation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e)) from e


def _list_files_sync() -> list[dict[str, Any]]:
    """List files synchronously (helper for thread - ASYNC230)."""
    files = []
    for file_path in UPLOAD_DIR.iterdir():
        if file_path.is_file():
            stat = file_path.stat()
            files.append(
                {
                    "name": file_path.name,
                    "path": str(file_path),
                    "size": stat.st_size,
                    "modified": stat.st_mtime,
                    "type": _get_file_type(file_path.name),
                }
            )
    return files


@router.get("/files")
async def list_uploaded_files() -> dict[str, Any]:
    """List all uploaded genomics files."""
    # Run file operations in thread to avoid blocking (ASYNC230)
    files = await asyncio.to_thread(_list_files_sync)
    return {"files": sorted(files, key=lambda x: x["modified"], reverse=True)}


def _get_file_type(filename: str) -> str:
    """Determine file type from extension."""
    if filename.endswith((".vcf", ".vcf.gz")):
        return "vcf"
    elif filename.endswith((".fastq", ".fastq.gz", ".fq", ".fq.gz")):
        return "fastq"
    elif filename.endswith((".bam", ".cram")):
        return "alignment"
    elif filename.endswith((".fa", ".fasta", ".fa.gz", ".fasta.gz")):
        return "reference"
    return "unknown"


def _delete_file_sync(file_path: Path) -> bool:
    """Delete file synchronously (helper for thread - ASYNC230).

    Returns True if deleted, raises exception otherwise.
    """
    if not file_path.exists():
        return False

    # Security: ensure file is within upload directory
    if not file_path.resolve().is_relative_to(UPLOAD_DIR.resolve()):
        raise PermissionError("Access denied")

    file_path.unlink()
    return True


@router.delete("/files/{filename}")
async def delete_file(filename: str) -> dict[str, str]:
    """Delete an uploaded file."""
    file_path = UPLOAD_DIR / filename

    try:
        # Run file operations in thread to avoid blocking (ASYNC230)
        deleted = await asyncio.to_thread(_delete_file_sync, file_path)
        if not deleted:
            raise HTTPException(status_code=404, detail="File not found")
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e)) from e

    logger.info(f"File deleted: {filename}")
    return {"status": "deleted", "filename": filename}


@router.get("/status/{job_id}")
async def get_analysis_status(job_id: int) -> AnalysisStatus:
    """Get status of an analysis job."""
    from sqlalchemy import select

    from bioforge.db import get_session_context
    from bioforge.models import Job

    async with get_session_context() as session:
        result = await session.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one_or_none()

        if not job:
            raise HTTPException(status_code=404, detail="Job not found")

        return AnalysisStatus(
            job_id=job.id,
            status=job.status,
            progress=job.progress or 0,
            message=job.progress_message or "",
            results=job.result,
        )


class VariantQuery(BaseModel):
    """Query for variant lookup."""

    chromosome: str
    position: int
    ref: str
    alt: str


@router.get("/clinvar/{rsid}")
async def get_clinvar_by_rsid(rsid: str) -> dict[str, Any]:
    """
    Look up variant in ClinVar by rsID.
    """
    if not rsid.startswith("rs"):
        rsid = f"rs{rsid}"

    try:
        from bioforge.integrations.clinvar import ClinVarAPI

        clinvar = ClinVarAPI()
        result = await clinvar.get_by_rsid(rsid)

        if not result:
            raise HTTPException(status_code=404, detail=f"No ClinVar entry found for {rsid}")

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"ClinVar lookup failed for {rsid}: {e}")
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post("/variants/query")
async def query_variant(request: VariantQuery) -> dict[str, Any]:
    """
    Query variant by genomic position.
    Returns ClinVar and frequency data.
    """
    try:
        from bioforge.integrations.clinvar import ClinVarAPI

        clinvar = ClinVarAPI()

        result = await clinvar.search_variant(
            chromosome=request.chromosome,
            position=request.position,
            ref=request.ref,
            alt=request.alt,
        )

        if not result:
            return {
                "found": False,
                "chromosome": request.chromosome,
                "position": request.position,
                "ref": request.ref,
                "alt": request.alt,
                "clinvar": None,
                "message": "Variant not found in ClinVar",
            }

        return {
            "found": True,
            "chromosome": request.chromosome,
            "position": request.position,
            "ref": request.ref,
            "alt": request.alt,
            "clinvar": result,
        }

    except Exception as e:
        logger.error(f"Variant query failed: {e}")
        raise HTTPException(status_code=500, detail=str(e)) from e
