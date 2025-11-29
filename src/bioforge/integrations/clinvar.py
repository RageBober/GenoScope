"""
ClinVar API Integration.

Uses NCBI E-utilities API for ClinVar clinical significance data.
API Documentation: https://www.ncbi.nlm.nih.gov/clinvar/docs/api/
"""

import logging
import xml.etree.ElementTree as ET
from typing import Any
from urllib.parse import quote

import httpx

logger = logging.getLogger(__name__)


class ClinVarAPI:
    """
    ClinVar API client for clinical significance data.
    
    Uses NCBI E-utilities (free, no API key required for <3 req/sec).
    For higher rate limits, set NCBI_API_KEY environment variable.
    """
    
    ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
    ESUMMARY_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
    EFETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
    
    # Clinical significance mapping
    SIGNIFICANCE_MAP = {
        "pathogenic": "pathogenic",
        "likely pathogenic": "likely_pathogenic",
        "uncertain significance": "uncertain_significance",
        "likely benign": "likely_benign",
        "benign": "benign",
        "conflicting interpretations of pathogenicity": "conflicting",
        "drug response": "drug_response",
        "risk factor": "risk_factor",
        "association": "association",
        "protective": "protective",
        "not provided": "not_provided",
    }
    
    def __init__(self, api_key: str | None = None, timeout: float = 30.0):
        """
        Initialize ClinVar API client.
        
        Args:
            api_key: Optional NCBI API key for higher rate limits
            timeout: Request timeout in seconds
        """
        self.api_key = api_key
        self.timeout = timeout
        self._client: httpx.AsyncClient | None = None
    
    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create async HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=self.timeout)
        return self._client
    
    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
    
    def _add_api_key(self, params: dict) -> dict:
        """Add API key to params if available."""
        if self.api_key:
            params["api_key"] = self.api_key
        return params
    
    async def search_variant(
        self,
        chromosome: str,
        position: int,
        ref: str,
        alt: str,
        assembly: str = "GRCh38"
    ) -> dict[str, Any] | None:
        """
        Search ClinVar for a variant by genomic coordinates.
        
        Args:
            chromosome: Chromosome (e.g., "1", "chr1")
            position: Genomic position (1-based)
            ref: Reference allele
            alt: Alternative allele
            assembly: Genome assembly (GRCh38 or GRCh37)
            
        Returns:
            Dict with clinical data or None if not found
        """
        # Normalize chromosome
        chrom = chromosome.replace("chr", "")
        
        # Build search query for ClinVar
        # Format: chr:pos:ref>alt
        query = f"{chrom}[chr] AND {position}[chrpos38]"
        
        try:
            client = await self._get_client()
            
            # Step 1: Search for variant ID
            search_params = self._add_api_key({
                "db": "clinvar",
                "term": query,
                "retmode": "json",
                "retmax": 10
            })
            
            response = await client.get(self.ESEARCH_URL, params=search_params)
            response.raise_for_status()
            search_data = response.json()
            
            id_list = search_data.get("esearchresult", {}).get("idlist", [])
            if not id_list:
                logger.info(f"Variant not found in ClinVar: {chrom}:{position} {ref}>{alt}")
                return None
            
            # Step 2: Get summary for each ID and find matching variant
            for var_id in id_list[:5]:  # Check first 5 results
                summary = await self._get_variant_summary(var_id)
                if summary and self._matches_variant(summary, ref, alt):
                    return summary
            
            # If no exact match found, return first result with warning
            if id_list:
                summary = await self._get_variant_summary(id_list[0])
                if summary:
                    summary["exact_match"] = False
                    return summary
            
            return None
            
        except httpx.HTTPError as e:
            logger.error(f"ClinVar API HTTP error: {e}")
            return None
        except Exception as e:
            logger.error(f"ClinVar query failed: {e}")
            return None
    
    async def _get_variant_summary(self, variation_id: str) -> dict[str, Any] | None:
        """Get variant summary by ClinVar variation ID."""
        try:
            client = await self._get_client()
            
            params = self._add_api_key({
                "db": "clinvar",
                "id": variation_id,
                "retmode": "json"
            })
            
            response = await client.get(self.ESUMMARY_URL, params=params)
            response.raise_for_status()
            data = response.json()
            
            result = data.get("result", {})
            var_data = result.get(variation_id, {})
            
            if not var_data or "error" in var_data:
                return None
            
            return self._parse_summary(var_data, variation_id)
            
        except Exception as e:
            logger.error(f"Failed to get ClinVar summary: {e}")
            return None
    
    def _parse_summary(self, data: dict, variation_id: str) -> dict[str, Any]:
        """Parse ClinVar summary response."""
        # Get clinical significance
        clinical_sig = data.get("clinical_significance", {})
        description = clinical_sig.get("description", "").lower()
        
        # Normalize significance
        normalized_sig = self.SIGNIFICANCE_MAP.get(description, description)
        
        # Get review status (star rating)
        review_status = clinical_sig.get("review_status", "")
        stars = self._get_star_rating(review_status)
        
        # Get gene information
        genes = data.get("genes", [])
        gene_info = genes[0] if genes else {}
        
        # Get variant details
        variation_set = data.get("variation_set", [{}])[0]
        
        return {
            "variation_id": variation_id,
            "accession": data.get("accession"),
            "title": data.get("title"),
            "clinical_significance": normalized_sig,
            "clinical_significance_raw": description,
            "review_status": review_status,
            "star_rating": stars,
            "gene_symbol": gene_info.get("symbol"),
            "gene_id": gene_info.get("geneid"),
            "molecular_consequence": variation_set.get("variant_type"),
            "conditions": self._parse_conditions(data.get("trait_set", [])),
            "last_evaluated": clinical_sig.get("last_evaluated"),
            "submitter_count": len(data.get("supporting_submissions", {}).get("scv", [])),
            "exact_match": True,
            "url": f"https://www.ncbi.nlm.nih.gov/clinvar/variation/{variation_id}/",
        }
    
    def _parse_conditions(self, trait_set: list) -> list[dict]:
        """Parse associated conditions/diseases."""
        conditions = []
        for trait in trait_set:
            for t in trait.get("trait", []):
                conditions.append({
                    "name": t.get("trait_name"),
                    "medgen_id": t.get("trait_xrefs", {}).get("medgen"),
                })
        return conditions
    
    def _get_star_rating(self, review_status: str) -> int:
        """Convert review status to star rating (0-4)."""
        status_lower = review_status.lower()
        
        if "practice guideline" in status_lower:
            return 4
        elif "expert panel" in status_lower:
            return 3
        elif "multiple submitters" in status_lower and "no conflicts" in status_lower:
            return 2
        elif "single submitter" in status_lower or "criteria provided" in status_lower:
            return 1
        else:
            return 0
    
    def _matches_variant(self, summary: dict, ref: str, alt: str) -> bool:
        """Check if summary matches the queried ref/alt alleles."""
        title = summary.get("title", "").upper()
        return f"{ref.upper()}>" in title and f">{alt.upper()}" in title
    
    async def get_by_rsid(self, rsid: str) -> dict[str, Any] | None:
        """
        Search ClinVar by rsID.
        
        Args:
            rsid: dbSNP ID (e.g., "rs123456")
            
        Returns:
            Dict with clinical data or None
        """
        try:
            client = await self._get_client()
            
            # Search by rsID
            params = self._add_api_key({
                "db": "clinvar",
                "term": f"{rsid}[variant_name]",
                "retmode": "json",
                "retmax": 5
            })
            
            response = await client.get(self.ESEARCH_URL, params=params)
            response.raise_for_status()
            data = response.json()
            
            id_list = data.get("esearchresult", {}).get("idlist", [])
            if not id_list:
                return None
            
            return await self._get_variant_summary(id_list[0])
            
        except Exception as e:
            logger.error(f"ClinVar rsID query failed: {e}")
            return None
    
    async def get_by_variation_id(self, variation_id: int | str) -> dict[str, Any] | None:
        """
        Get variant by ClinVar variation ID directly.
        
        Args:
            variation_id: ClinVar variation ID
            
        Returns:
            Dict with clinical data
        """
        return await self._get_variant_summary(str(variation_id))
    
    def interpret_significance(self, significance: str) -> dict[str, Any]:
        """
        Interpret clinical significance for reporting.
        
        Args:
            significance: Normalized clinical significance
            
        Returns:
            Dict with interpretation and actionability
        """
        interpretations = {
            "pathogenic": {
                "category": "pathogenic",
                "severity": "high",
                "actionable": True,
                "description": "This variant is considered disease-causing",
                "recommendation": "Genetic counseling recommended",
            },
            "likely_pathogenic": {
                "category": "likely_pathogenic", 
                "severity": "high",
                "actionable": True,
                "description": "This variant is likely disease-causing (>90% certainty)",
                "recommendation": "Genetic counseling recommended",
            },
            "uncertain_significance": {
                "category": "vus",
                "severity": "unknown",
                "actionable": False,
                "description": "Insufficient evidence to classify this variant",
                "recommendation": "May warrant periodic reassessment",
            },
            "likely_benign": {
                "category": "likely_benign",
                "severity": "low",
                "actionable": False,
                "description": "This variant is likely not disease-causing",
                "recommendation": "No action typically required",
            },
            "benign": {
                "category": "benign",
                "severity": "none",
                "actionable": False,
                "description": "This variant is not disease-causing",
                "recommendation": "No action required",
            },
            "conflicting": {
                "category": "conflicting",
                "severity": "unknown",
                "actionable": False,
                "description": "Different labs have conflicting interpretations",
                "recommendation": "Review individual submissions; may warrant further evaluation",
            },
        }
        
        return interpretations.get(significance, {
            "category": significance,
            "severity": "unknown",
            "actionable": False,
            "description": f"Classification: {significance}",
            "recommendation": "Review on case-by-case basis",
        })


# Singleton instance
clinvar_api = ClinVarAPI()


async def get_clinical_significance(
    chromosome: str,
    position: int,
    ref: str,
    alt: str
) -> dict[str, Any] | None:
    """
    Convenience function to get clinical significance.
    
    Args:
        chromosome: Chromosome
        position: Position (1-based)
        ref: Reference allele
        alt: Alternative allele
        
    Returns:
        ClinVar data with clinical significance
    """
    return await clinvar_api.search_variant(chromosome, position, ref, alt)
