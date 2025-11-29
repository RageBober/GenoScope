"""
Variant Annotation Service.

Unified service for annotating variants with clinical and population data.
Combines ClinVar, gnomAD, and other sources.
"""

import asyncio
import logging
from typing import Any

from .clinvar import clinvar_api, ClinVarAPI
from .gnomad import gnomad_api, GnomADAPI

logger = logging.getLogger(__name__)


class VariantAnnotator:
    """
    Unified variant annotation service.
    
    Fetches and combines data from multiple sources:
    - ClinVar: Clinical significance
    - gnomAD: Population frequencies
    - Gene constraint scores
    """
    
    def __init__(
        self,
        clinvar: ClinVarAPI | None = None,
        gnomad: GnomADAPI | None = None
    ):
        """Initialize with API clients."""
        self.clinvar = clinvar or clinvar_api
        self.gnomad = gnomad or gnomad_api
    
    async def annotate_variant(
        self,
        chromosome: str,
        position: int,
        ref: str,
        alt: str,
        gene_symbol: str | None = None
    ) -> dict[str, Any]:
        """
        Fully annotate a single variant.
        
        Args:
            chromosome: Chromosome
            position: Position (1-based)
            ref: Reference allele
            alt: Alternative allele
            gene_symbol: Optional gene symbol for constraint data
            
        Returns:
            Dict with combined annotations
        """
        # Fetch data in parallel
        tasks = [
            self.gnomad.get_variant(chromosome, position, ref, alt),
            self.clinvar.search_variant(chromosome, position, ref, alt),
        ]
        
        if gene_symbol:
            tasks.append(self.gnomad.get_gene_constraint(gene_symbol))
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        gnomad_data = results[0] if not isinstance(results[0], Exception) else None
        clinvar_data = results[1] if not isinstance(results[1], Exception) else None
        constraint_data = None
        if len(results) > 2:
            constraint_data = results[2] if not isinstance(results[2], Exception) else None
        
        # Build annotation result
        annotation = {
            "variant": {
                "chromosome": chromosome,
                "position": position,
                "ref": ref,
                "alt": alt,
            },
            "gnomad": self._format_gnomad(gnomad_data),
            "clinvar": self._format_clinvar(clinvar_data),
            "gene_constraint": constraint_data,
            "interpretation": self._generate_interpretation(gnomad_data, clinvar_data),
        }
        
        return annotation
    
    async def annotate_batch(
        self,
        variants: list[dict[str, Any]],
        concurrency: int = 5
    ) -> list[dict[str, Any]]:
        """
        Annotate multiple variants with rate limiting.
        
        Args:
            variants: List of variant dicts with chr, pos, ref, alt
            concurrency: Max concurrent requests
            
        Returns:
            List of annotated variants
        """
        semaphore = asyncio.Semaphore(concurrency)
        
        async def annotate_with_limit(variant: dict) -> dict:
            async with semaphore:
                result = await self.annotate_variant(
                    chromosome=variant.get("chromosome") or variant.get("chr"),
                    position=variant.get("position") or variant.get("pos"),
                    ref=variant.get("ref"),
                    alt=variant.get("alt"),
                    gene_symbol=variant.get("gene_symbol"),
                )
                # Add delay to respect rate limits
                await asyncio.sleep(0.5)
                return result
        
        tasks = [annotate_with_limit(v) for v in variants]
        return await asyncio.gather(*tasks)
    
    def _format_gnomad(self, data: dict | None) -> dict[str, Any]:
        """Format gnomAD data for output."""
        if not data:
            return {
                "found": False,
                "allele_frequency": None,
                "interpretation": "Not found in gnomAD - may be novel or very rare"
            }
        
        af = data.get("global_af")
        freq_interp = self.gnomad.interpret_frequency(af)
        
        return {
            "found": True,
            "allele_frequency": af,
            "allele_count": data.get("global_ac"),
            "allele_number": data.get("global_an"),
            "homozygotes": data.get("homozygotes"),
            "populations": data.get("populations", {}),
            "source": data.get("source"),
            "rsids": data.get("rsids", []),
            "interpretation": freq_interp.get("interpretation"),
            "is_rare": freq_interp.get("is_rare"),
        }
    
    def _format_clinvar(self, data: dict | None) -> dict[str, Any]:
        """Format ClinVar data for output."""
        if not data:
            return {
                "found": False,
                "clinical_significance": None,
                "interpretation": "Not found in ClinVar"
            }
        
        sig = data.get("clinical_significance", "")
        sig_interp = self.clinvar.interpret_significance(sig)
        
        return {
            "found": True,
            "variation_id": data.get("variation_id"),
            "clinical_significance": sig,
            "clinical_significance_raw": data.get("clinical_significance_raw"),
            "review_status": data.get("review_status"),
            "star_rating": data.get("star_rating"),
            "conditions": data.get("conditions", []),
            "gene_symbol": data.get("gene_symbol"),
            "submitter_count": data.get("submitter_count"),
            "url": data.get("url"),
            "interpretation": sig_interp,
            "actionable": sig_interp.get("actionable", False),
        }
    
    def _generate_interpretation(
        self,
        gnomad: dict | None,
        clinvar: dict | None
    ) -> dict[str, Any]:
        """Generate combined clinical interpretation."""
        # Determine pathogenicity evidence
        evidence = []
        classification = "unknown"
        actionable = False
        confidence = "low"
        
        # ClinVar evidence
        if clinvar:
            sig = clinvar.get("clinical_significance", "")
            stars = clinvar.get("star_rating", 0)
            
            if sig in ("pathogenic", "likely_pathogenic"):
                evidence.append(f"ClinVar: {sig} ({stars} star{'s' if stars != 1 else ''})")
                classification = sig
                actionable = True
                if stars >= 2:
                    confidence = "high"
                else:
                    confidence = "moderate"
            elif sig == "benign":
                evidence.append(f"ClinVar: benign ({stars} stars)")
                classification = "benign"
                confidence = "high" if stars >= 2 else "moderate"
            elif sig == "likely_benign":
                evidence.append(f"ClinVar: likely benign ({stars} stars)")
                classification = "likely_benign"
            elif sig == "uncertain_significance":
                evidence.append("ClinVar: VUS (uncertain significance)")
                classification = "vus"
            elif sig == "conflicting":
                evidence.append("ClinVar: conflicting interpretations")
                classification = "conflicting"
        
        # gnomAD frequency evidence
        if gnomad:
            af = gnomad.get("global_af")
            if af is not None:
                if af > 0.01:
                    evidence.append(f"gnomAD: common variant (AF={af:.4f}) - argues against pathogenicity")
                    if classification in ("unknown", "vus"):
                        classification = "likely_benign"
                elif af > 0.001:
                    evidence.append(f"gnomAD: low frequency (AF={af:.4f})")
                else:
                    evidence.append(f"gnomAD: rare (AF={af:.6f}) - consistent with pathogenicity")
            else:
                evidence.append("gnomAD: not found - may be novel")
        
        # Build recommendation
        recommendation = self._build_recommendation(classification, actionable, confidence)
        
        return {
            "classification": classification,
            "confidence": confidence,
            "actionable": actionable,
            "evidence": evidence,
            "recommendation": recommendation,
        }
    
    def _build_recommendation(
        self,
        classification: str,
        actionable: bool,
        confidence: str
    ) -> str:
        """Build clinical recommendation text."""
        if classification in ("pathogenic", "likely_pathogenic"):
            return "This variant is clinically significant. Genetic counseling is recommended to discuss implications and management options."
        elif classification == "vus":
            return "This variant is of uncertain significance. Consider periodic reassessment as new evidence becomes available."
        elif classification == "conflicting":
            return "This variant has conflicting interpretations. Review individual ClinVar submissions and consider additional testing."
        elif classification in ("benign", "likely_benign"):
            return "This variant is likely not disease-causing. No specific clinical action required based on this finding."
        else:
            return "Insufficient data for clinical interpretation. Consider functional studies or segregation analysis if clinically indicated."
    
    async def close(self):
        """Close API clients."""
        await self.clinvar.close()
        await self.gnomad.close()


# Singleton instance
annotator = VariantAnnotator()


async def annotate_variant(
    chromosome: str,
    position: int,
    ref: str,
    alt: str,
    gene_symbol: str | None = None
) -> dict[str, Any]:
    """
    Convenience function to annotate a single variant.
    """
    return await annotator.annotate_variant(
        chromosome, position, ref, alt, gene_symbol
    )
