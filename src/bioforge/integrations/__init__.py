"""
BioForge External Integrations.

Provides clients for external bioinformatics databases:
- ClinVar: Clinical variant significance
- gnomAD: Population allele frequencies
- Annotation: Unified variant annotation service
"""

from .annotation import VariantAnnotator, annotate_variant, annotator
from .clinvar import ClinVarAPI, clinvar_api
from .gnomad import GnomADAPI, gnomad_api


__all__ = [
    # ClinVar
    "ClinVarAPI",
    # gnomAD
    "GnomADAPI",
    # Annotation service
    "VariantAnnotator",
    "annotate_variant",
    "annotator",
    "clinvar_api",
    "gnomad_api",
]
