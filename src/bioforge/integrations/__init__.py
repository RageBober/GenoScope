"""
BioForge External Integrations.

Provides clients for external bioinformatics databases:
- ClinVar: Clinical variant significance
- gnomAD: Population allele frequencies
- Annotation: Unified variant annotation service
"""

from .clinvar import ClinVarAPI, clinvar_api, get_clinical_significance
from .gnomad import GnomADAPI, gnomad_api, get_variant_frequency
from .annotation import VariantAnnotator, annotator, annotate_variant

__all__ = [
    # ClinVar
    "ClinVarAPI",
    "clinvar_api",
    "get_clinical_significance",
    # gnomAD
    "GnomADAPI", 
    "gnomad_api",
    "get_variant_frequency",
    # Annotation service
    "VariantAnnotator",
    "annotator",
    "annotate_variant",
]
