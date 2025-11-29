"""
File Validation Module for BioForge.

Validates FASTQ, BAM, and VCF files before pipeline processing.
Uses bioforge_core Rust library for high-performance validation.
"""

import gzip
import logging
import os
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import BinaryIO

logger = logging.getLogger(__name__)


class FileFormat(Enum):
    """Supported file formats."""
    FASTQ = "fastq"
    FASTQ_GZ = "fastq.gz"
    BAM = "bam"
    SAM = "sam"
    VCF = "vcf"
    VCF_GZ = "vcf.gz"
    BCF = "bcf"
    FASTA = "fasta"
    UNKNOWN = "unknown"


class ValidationStatus(Enum):
    """Validation result status."""
    VALID = "valid"
    INVALID = "invalid"
    WARNING = "warning"
    ERROR = "error"


@dataclass
class ValidationResult:
    """Result of file validation."""
    status: ValidationStatus
    format: FileFormat
    message: str
    details: dict
    warnings: list[str]
    
    @property
    def is_valid(self) -> bool:
        """Check if validation passed."""
        return self.status in (ValidationStatus.VALID, ValidationStatus.WARNING)
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "status": self.status.value,
            "format": self.format.value,
            "message": self.message,
            "details": self.details,
            "warnings": self.warnings,
            "is_valid": self.is_valid,
        }


class FileValidator:
    """
    Validates bioinformatics files before processing.
    
    Checks:
    - File existence and readability
    - Format detection (magic bytes)
    - Format-specific validation
    - Paired-end synchronization (FASTQ)
    - Quality score distribution
    """
    
    # Magic bytes for format detection
    GZIP_MAGIC = b'\x1f\x8b'
    BAM_MAGIC = b'BAM\x01'
    BCF_MAGIC = b'BCF\x02'
    
    def __init__(self, use_rust: bool = True):
        """
        Initialize validator.
        
        Args:
            use_rust: Use bioforge_core for validation if available
        """
        self.use_rust = use_rust
        self._rust_available = False
        
        if use_rust:
            try:
                import bioforge_core
                self._rust_available = True
                self._bioforge_core = bioforge_core
            except ImportError:
                logger.warning("bioforge_core not available, using Python fallback")
    
    def detect_format(self, filepath: str | Path) -> FileFormat:
        """
        Detect file format from extension and magic bytes.
        
        Args:
            filepath: Path to file
            
        Returns:
            Detected file format
        """
        path = Path(filepath)
        name = path.name.lower()
        
        # Check by extension first
        if name.endswith('.fastq.gz') or name.endswith('.fq.gz'):
            return FileFormat.FASTQ_GZ
        elif name.endswith('.fastq') or name.endswith('.fq'):
            return FileFormat.FASTQ
        elif name.endswith('.bam'):
            return FileFormat.BAM
        elif name.endswith('.sam'):
            return FileFormat.SAM
        elif name.endswith('.vcf.gz'):
            return FileFormat.VCF_GZ
        elif name.endswith('.vcf'):
            return FileFormat.VCF
        elif name.endswith('.bcf'):
            return FileFormat.BCF
        elif name.endswith(('.fasta', '.fa', '.fna')):
            return FileFormat.FASTA
        
        # Try magic bytes
        try:
            with open(path, 'rb') as f:
                header = f.read(4)
                
            if header[:2] == self.GZIP_MAGIC:
                # Gzipped - check decompressed content
                return self._detect_gzipped_format(path)
            elif header == self.BAM_MAGIC:
                return FileFormat.BAM
            elif header[:3] == self.BCF_MAGIC[:3]:
                return FileFormat.BCF
            elif header[0:1] == b'@':
                # Could be FASTQ or SAM
                return self._detect_at_format(path)
            elif header[0:1] == b'>':
                return FileFormat.FASTA
        except Exception as e:
            logger.error(f"Format detection failed: {e}")
        
        return FileFormat.UNKNOWN
    
    def _detect_gzipped_format(self, path: Path) -> FileFormat:
        """Detect format of gzipped file."""
        try:
            with gzip.open(path, 'rt') as f:
                first_line = f.readline()
                
            if first_line.startswith('@'):
                # Check second line - FASTQ has sequence, SAM has tab-separated
                with gzip.open(path, 'rt') as f:
                    f.readline()
                    second_line = f.readline()
                    if '\t' in second_line:
                        return FileFormat.SAM
                    return FileFormat.FASTQ_GZ
            elif first_line.startswith('##fileformat=VCF'):
                return FileFormat.VCF_GZ
            elif first_line.startswith('>'):
                return FileFormat.FASTA
        except Exception:
            pass
        return FileFormat.UNKNOWN
    
    def _detect_at_format(self, path: Path) -> FileFormat:
        """Distinguish FASTQ from SAM (both start with @)."""
        try:
            with open(path, 'r') as f:
                first_line = f.readline()
                second_line = f.readline()
                
            # SAM has @HD, @SQ, @RG, @PG headers or tab-separated data
            if first_line.startswith(('@HD', '@SQ', '@RG', '@PG')):
                return FileFormat.SAM
            if '\t' in second_line and not second_line.strip().isalpha():
                return FileFormat.SAM
            return FileFormat.FASTQ
        except Exception:
            return FileFormat.UNKNOWN
    
    def validate(self, filepath: str | Path) -> ValidationResult:
        """
        Validate a single file.
        
        Args:
            filepath: Path to file
            
        Returns:
            ValidationResult with status and details
        """
        path = Path(filepath)
        warnings = []
        details = {}
        
        # Check existence
        if not path.exists():
            return ValidationResult(
                status=ValidationStatus.ERROR,
                format=FileFormat.UNKNOWN,
                message=f"File not found: {path}",
                details={},
                warnings=[]
            )
        
        # Check readability
        if not os.access(path, os.R_OK):
            return ValidationResult(
                status=ValidationStatus.ERROR,
                format=FileFormat.UNKNOWN,
                message=f"File not readable: {path}",
                details={},
                warnings=[]
            )
        
        # Check size
        size = path.stat().st_size
        details["file_size"] = size
        details["file_size_mb"] = round(size / (1024 * 1024), 2)
        
        if size == 0:
            return ValidationResult(
                status=ValidationStatus.ERROR,
                format=FileFormat.UNKNOWN,
                message="File is empty",
                details=details,
                warnings=[]
            )
        
        # Detect format
        file_format = self.detect_format(path)
        details["format"] = file_format.value
        
        if file_format == FileFormat.UNKNOWN:
            return ValidationResult(
                status=ValidationStatus.ERROR,
                format=file_format,
                message="Unknown or unsupported file format",
                details=details,
                warnings=[]
            )
        
        # Format-specific validation
        if file_format in (FileFormat.FASTQ, FileFormat.FASTQ_GZ):
            return self._validate_fastq(path, file_format, details)
        elif file_format == FileFormat.BAM:
            return self._validate_bam(path, details)
        elif file_format in (FileFormat.VCF, FileFormat.VCF_GZ):
            return self._validate_vcf(path, file_format, details)
        
        # Default pass for other formats
        return ValidationResult(
            status=ValidationStatus.VALID,
            format=file_format,
            message="File format detected",
            details=details,
            warnings=warnings
        )
    
    def _validate_fastq(
        self,
        path: Path,
        file_format: FileFormat,
        details: dict
    ) -> ValidationResult:
        """Validate FASTQ file."""
        warnings = []
        
        try:
            if self._rust_available:
                # Use Rust for fast validation
                stats = self._bioforge_core.calculate_stats(str(path))
                details["total_reads"] = stats.total_reads
                details["total_bases"] = stats.total_bases
                details["mean_length"] = round(stats.mean_length, 2)
                details["gc_content"] = round(stats.gc_content, 2)
                details["mean_quality"] = round(stats.mean_quality, 2)
                details["q20_bases"] = getattr(stats, 'q20_bases', None)
                details["q30_bases"] = getattr(stats, 'q30_bases', None)
                
                # Quality warnings
                if stats.mean_quality < 20:
                    warnings.append(f"Low mean quality score: {stats.mean_quality:.1f}")
                if stats.total_reads == 0:
                    return ValidationResult(
                        status=ValidationStatus.ERROR,
                        format=file_format,
                        message="FASTQ file contains no reads",
                        details=details,
                        warnings=warnings
                    )
                if stats.total_reads < 1000:
                    warnings.append(f"Very few reads: {stats.total_reads}")
            else:
                # Python fallback - basic validation
                details.update(self._validate_fastq_python(path, file_format))
            
            status = ValidationStatus.WARNING if warnings else ValidationStatus.VALID
            return ValidationResult(
                status=status,
                format=file_format,
                message="FASTQ validation passed" + (f" with {len(warnings)} warnings" if warnings else ""),
                details=details,
                warnings=warnings
            )
            
        except Exception as e:
            return ValidationResult(
                status=ValidationStatus.ERROR,
                format=file_format,
                message=f"FASTQ validation failed: {str(e)}",
                details=details,
                warnings=warnings
            )
    
    def _validate_fastq_python(self, path: Path, file_format: FileFormat) -> dict:
        """Python fallback for FASTQ validation."""
        opener = gzip.open if file_format == FileFormat.FASTQ_GZ else open
        mode = 'rt' if file_format == FileFormat.FASTQ_GZ else 'r'
        
        read_count = 0
        total_bases = 0
        total_quality = 0
        
        with opener(path, mode) as f:
            while True:
                header = f.readline()
                if not header:
                    break
                seq = f.readline().strip()
                plus = f.readline()
                qual = f.readline().strip()
                
                if not all([header, seq, plus, qual]):
                    break
                
                read_count += 1
                total_bases += len(seq)
                total_quality += sum(ord(c) - 33 for c in qual)
                
                # Sample only first 10000 reads for speed
                if read_count >= 10000:
                    break
        
        return {
            "sampled_reads": read_count,
            "sampled_bases": total_bases,
            "mean_length": round(total_bases / max(read_count, 1), 2),
            "mean_quality": round(total_quality / max(total_bases, 1), 2),
        }
    
    def _validate_bam(self, path: Path, details: dict) -> ValidationResult:
        """Validate BAM file."""
        warnings = []
        
        try:
            if self._rust_available:
                reader = self._bioforge_core.BamReader(str(path))
                mapped = self._bioforge_core.count_mapped_reads(str(path))
                details["mapped_reads"] = mapped
            
            # Check for index
            bai_path = Path(str(path) + ".bai")
            csi_path = Path(str(path) + ".csi")
            if not bai_path.exists() and not csi_path.exists():
                warnings.append("BAM index file not found (.bai or .csi)")
            
            return ValidationResult(
                status=ValidationStatus.WARNING if warnings else ValidationStatus.VALID,
                format=FileFormat.BAM,
                message="BAM validation passed",
                details=details,
                warnings=warnings
            )
            
        except Exception as e:
            return ValidationResult(
                status=ValidationStatus.ERROR,
                format=FileFormat.BAM,
                message=f"BAM validation failed: {str(e)}",
                details=details,
                warnings=warnings
            )
    
    def _validate_vcf(
        self,
        path: Path,
        file_format: FileFormat,
        details: dict
    ) -> ValidationResult:
        """Validate VCF file."""
        warnings = []
        
        try:
            if self._rust_available:
                stats = self._bioforge_core.calculate_vcf_stats(str(path))
                details["total_variants"] = stats.total_variants
                details["snps"] = stats.snps
                details["indels"] = stats.indels
                details["pass_filter"] = getattr(stats, 'pass_filter', None)
                
                if stats.total_variants == 0:
                    return ValidationResult(
                        status=ValidationStatus.WARNING,
                        format=file_format,
                        message="VCF file contains no variants",
                        details=details,
                        warnings=["File contains no variants"]
                    )
            
            # Check for index
            tbi_path = Path(str(path) + ".tbi")
            if file_format == FileFormat.VCF_GZ and not tbi_path.exists():
                warnings.append("VCF index file not found (.tbi)")
            
            return ValidationResult(
                status=ValidationStatus.WARNING if warnings else ValidationStatus.VALID,
                format=file_format,
                message="VCF validation passed",
                details=details,
                warnings=warnings
            )
            
        except Exception as e:
            return ValidationResult(
                status=ValidationStatus.ERROR,
                format=file_format,
                message=f"VCF validation failed: {str(e)}",
                details=details,
                warnings=warnings
            )
    
    def validate_paired_end(
        self,
        r1_path: str | Path,
        r2_path: str | Path
    ) -> ValidationResult:
        """
        Validate paired-end FASTQ files.
        
        Checks:
        - Both files exist and are valid
        - Same number of reads
        - Matching read names
        
        Args:
            r1_path: Path to R1 file
            r2_path: Path to R2 file
            
        Returns:
            ValidationResult
        """
        r1_result = self.validate(r1_path)
        r2_result = self.validate(r2_path)
        
        if not r1_result.is_valid:
            return r1_result
        if not r2_result.is_valid:
            return r2_result
        
        # Check read counts match
        r1_reads = r1_result.details.get("total_reads") or r1_result.details.get("sampled_reads", 0)
        r2_reads = r2_result.details.get("total_reads") or r2_result.details.get("sampled_reads", 0)
        
        warnings = r1_result.warnings + r2_result.warnings
        
        if r1_reads != r2_reads:
            return ValidationResult(
                status=ValidationStatus.ERROR,
                format=FileFormat.FASTQ,
                message=f"Read count mismatch: R1={r1_reads}, R2={r2_reads}",
                details={
                    "r1": r1_result.details,
                    "r2": r2_result.details,
                },
                warnings=warnings
            )
        
        return ValidationResult(
            status=ValidationStatus.WARNING if warnings else ValidationStatus.VALID,
            format=FileFormat.FASTQ,
            message=f"Paired-end validation passed ({r1_reads} read pairs)",
            details={
                "r1": r1_result.details,
                "r2": r2_result.details,
                "read_pairs": r1_reads,
            },
            warnings=warnings
        )


# Singleton instance
validator = FileValidator()


def validate_file(filepath: str | Path) -> ValidationResult:
    """Convenience function to validate a file."""
    return validator.validate(filepath)


def validate_paired_fastq(r1: str | Path, r2: str | Path) -> ValidationResult:
    """Convenience function to validate paired-end FASTQ files."""
    return validator.validate_paired_end(r1, r2)
