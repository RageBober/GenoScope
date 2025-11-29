"""
gnomAD (Genome Aggregation Database) API Integration.

Uses the gnomAD GraphQL API for real population frequency data.
API Documentation: https://gnomad.broadinstitute.org/api
"""

import logging
from typing import Any
from functools import lru_cache

import httpx

logger = logging.getLogger(__name__)


class GnomADAPI:
    """
    gnomAD API client for population frequency data.
    
    Uses GraphQL API - no authentication required.
    Rate limit: Be respectful, add delays for batch queries.
    """
    
    GRAPHQL_URL = "https://gnomad.broadinstitute.org/api"
    
    def __init__(self, timeout: float = 30.0):
        """Initialize gnomAD API client."""
        self.timeout = timeout
        self._client: httpx.AsyncClient | None = None
    
    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create async HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=self.timeout,
                headers={"Content-Type": "application/json"}
            )
        return self._client
    
    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
    
    async def get_variant(
        self,
        chromosome: str,
        position: int,
        ref: str,
        alt: str,
        dataset: str = "gnomad_r4"
    ) -> dict[str, Any] | None:
        """
        Get variant information by genomic coordinates.
        
        Args:
            chromosome: Chromosome (e.g., "1", "X", "chr1")
            position: Genomic position (1-based)
            ref: Reference allele
            alt: Alternative allele
            dataset: gnomAD dataset version (gnomad_r3, gnomad_r4)
            
        Returns:
            Dict with population frequency data or None if not found
        """
        # Normalize chromosome (remove 'chr' prefix if present)
        chrom = chromosome.replace("chr", "")
        variant_id = f"{chrom}-{position}-{ref}-{alt}"
        
        query = """
        query VariantQuery($variantId: String!, $datasetId: DatasetId!) {
            variant(variantId: $variantId, dataset: $datasetId) {
                variantId
                chrom
                pos
                ref
                alt
                rsids
                genome {
                    ac
                    an
                    af
                    homozygote_count
                    populations {
                        id
                        ac
                        an
                        af
                    }
                }
                exome {
                    ac
                    an
                    af
                    homozygote_count
                    populations {
                        id
                        ac
                        an
                        af
                    }
                }
                flags
                clinvar_variant {
                    clinical_significance
                    clinvar_variation_id
                    review_status
                }
            }
        }
        """
        
        try:
            client = await self._get_client()
            response = await client.post(
                self.GRAPHQL_URL,
                json={
                    "query": query,
                    "variables": {
                        "variantId": variant_id,
                        "datasetId": dataset
                    }
                }
            )
            response.raise_for_status()
            data = response.json()
            
            if "errors" in data:
                logger.warning(f"gnomAD query errors: {data['errors']}")
                return None
            
            variant_data = data.get("data", {}).get("variant")
            if not variant_data:
                logger.info(f"Variant not found in gnomAD: {variant_id}")
                return None
            
            return self._parse_variant_response(variant_data)
            
        except httpx.HTTPError as e:
            logger.error(f"gnomAD API error: {e}")
            return None
        except Exception as e:
            logger.error(f"gnomAD query failed: {e}")
            return None
    
    def _parse_variant_response(self, data: dict) -> dict[str, Any]:
        """Parse gnomAD API response into standardized format."""
        result = {
            "variant_id": data.get("variantId"),
            "chromosome": data.get("chrom"),
            "position": data.get("pos"),
            "ref": data.get("ref"),
            "alt": data.get("alt"),
            "rsids": data.get("rsids", []),
            "flags": data.get("flags", []),
        }
        
        # Combine genome and exome frequencies
        genome = data.get("genome") or {}
        exome = data.get("exome") or {}
        
        # Prefer genome data, fallback to exome
        if genome.get("af") is not None:
            result["global_af"] = genome.get("af")
            result["global_ac"] = genome.get("ac")
            result["global_an"] = genome.get("an")
            result["homozygotes"] = genome.get("homozygote_count")
            result["populations"] = self._parse_populations(genome.get("populations", []))
            result["source"] = "genome"
        elif exome.get("af") is not None:
            result["global_af"] = exome.get("af")
            result["global_ac"] = exome.get("ac")
            result["global_an"] = exome.get("an")
            result["homozygotes"] = exome.get("homozygote_count")
            result["populations"] = self._parse_populations(exome.get("populations", []))
            result["source"] = "exome"
        else:
            result["global_af"] = None
            result["populations"] = {}
            result["source"] = None
        
        # ClinVar data if present
        clinvar = data.get("clinvar_variant")
        if clinvar:
            result["clinvar"] = {
                "significance": clinvar.get("clinical_significance"),
                "variation_id": clinvar.get("clinvar_variation_id"),
                "review_status": clinvar.get("review_status"),
            }
        
        return result
    
    def _parse_populations(self, populations: list) -> dict[str, float]:
        """Parse population frequencies into dict."""
        pop_map = {
            "afr": "african",
            "amr": "latino",
            "asj": "ashkenazi_jewish",
            "eas": "east_asian",
            "fin": "finnish",
            "nfe": "non_finnish_european",
            "sas": "south_asian",
            "oth": "other",
            "mid": "middle_eastern",
        }
        
        result = {}
        for pop in populations:
            pop_id = pop.get("id", "").lower()
            af = pop.get("af")
            if af is not None:
                name = pop_map.get(pop_id, pop_id)
                result[name] = af
        
        return result
    
    async def get_gene_constraint(self, gene_symbol: str) -> dict[str, Any] | None:
        """
        Get gene constraint scores (pLI, LOEUF, etc).
        
        Args:
            gene_symbol: Gene symbol (e.g., "BRCA1")
            
        Returns:
            Dict with constraint metrics
        """
        query = """
        query GeneConstraint($geneSymbol: String!) {
            gene(gene_symbol: $geneSymbol, reference_genome: GRCh38) {
                symbol
                gene_id
                gnomad_constraint {
                    pLI
                    lof_z
                    oe_lof
                    oe_lof_lower
                    oe_lof_upper
                    oe_mis
                    oe_mis_lower
                    oe_mis_upper
                    loeuf
                }
            }
        }
        """
        
        try:
            client = await self._get_client()
            response = await client.post(
                self.GRAPHQL_URL,
                json={
                    "query": query,
                    "variables": {"geneSymbol": gene_symbol}
                }
            )
            response.raise_for_status()
            data = response.json()
            
            gene_data = data.get("data", {}).get("gene")
            if not gene_data:
                return None
            
            constraint = gene_data.get("gnomad_constraint") or {}
            return {
                "gene_symbol": gene_data.get("symbol"),
                "gene_id": gene_data.get("gene_id"),
                "pLI": constraint.get("pLI"),
                "loeuf": constraint.get("loeuf"),
                "oe_lof": constraint.get("oe_lof"),
                "oe_lof_upper": constraint.get("oe_lof_upper"),
                "oe_mis": constraint.get("oe_mis"),
                "is_lof_constrained": (constraint.get("pLI") or 0) > 0.9,
            }
            
        except Exception as e:
            logger.error(f"Gene constraint query failed: {e}")
            return None
    
    def interpret_frequency(
        self,
        af: float | None,
        threshold_rare: float = 0.01,
        threshold_common: float = 0.05
    ) -> dict[str, Any]:
        """
        Interpret allele frequency for clinical significance.
        
        Args:
            af: Allele frequency (0-1)
            threshold_rare: Threshold for rare variants (default 1%)
            threshold_common: Threshold for common variants (default 5%)
            
        Returns:
            Dict with frequency interpretation
        """
        if af is None:
            return {
                "category": "not_found",
                "interpretation": "Variant not found in gnomAD - may be novel or very rare",
                "is_rare": True,
                "supports_pathogenicity": True,
            }
        
        if af >= threshold_common:
            return {
                "category": "common",
                "frequency": af,
                "interpretation": f"Common variant (AF={af:.4f}, >{threshold_common*100}%) - likely benign",
                "is_rare": False,
                "supports_pathogenicity": False,
            }
        elif af >= threshold_rare:
            return {
                "category": "low_frequency",
                "frequency": af,
                "interpretation": f"Low frequency variant (AF={af:.4f}, {threshold_rare*100}-{threshold_common*100}%)",
                "is_rare": False,
                "supports_pathogenicity": False,
            }
        elif af >= 0.001:
            return {
                "category": "rare",
                "frequency": af,
                "interpretation": f"Rare variant (AF={af:.4f}, 0.1-{threshold_rare*100}%)",
                "is_rare": True,
                "supports_pathogenicity": True,
            }
        else:
            return {
                "category": "ultra_rare",
                "frequency": af,
                "interpretation": f"Ultra-rare variant (AF={af:.6f}, <0.1%) - consistent with pathogenicity",
                "is_rare": True,
                "supports_pathogenicity": True,
            }


# Singleton instance
gnomad_api = GnomADAPI()


async def get_variant_frequency(
    chromosome: str,
    position: int,
    ref: str,
    alt: str
) -> dict[str, Any] | None:
    """
    Convenience function to get variant frequency.
    
    Args:
        chromosome: Chromosome
        position: Position
        ref: Reference allele
        alt: Alternative allele
        
    Returns:
        Variant data with frequencies
    """
    return await gnomad_api.get_variant(chromosome, position, ref, alt)
