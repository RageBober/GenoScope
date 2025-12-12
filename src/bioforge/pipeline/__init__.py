"""BioForge Pipeline Module.

Genomic analysis pipeline components:
- Alignment (BWA, Minimap2, STAR)
- Variant Calling (GATK, DeepVariant)
- Annotation (VEP, ClinVar, gnomAD)
- Quality Control (FastQC, MultiQC)
"""

from .alignment import AlignmentEngine, AlignmentStats
from .annotation import AnnotatedVariant, VariantAnnotator
from .qc import QCMetrics, QualityController
from .validators import (
    FileFormat,
    FileValidator,
    ValidationResult,
    ValidationStatus,
)
from .variant_calling import JointGenotyping, VariantCaller, VariantStats


__all__ = [
    # Alignment
    "AlignmentEngine",
    "AlignmentStats",
    "AnnotatedVariant",
    "FileFormat",
    # Validators
    "FileValidator",
    "JointGenotyping",
    "QCMetrics",
    # QC
    "QualityController",
    "ValidationResult",
    "ValidationStatus",
    # Annotation
    "VariantAnnotator",
    # Variant Calling
    "VariantCaller",
    "VariantStats",
]
