"""gnomAD Integration for BioForge.

Multi-source implementation with fallback:
1. Primary: gnomAD GraphQL API (v4 schema)
2. Fallback: MyVariant.info API (includes gnomAD data)

gnomAD GraphQL API is unofficial and schema changes frequently.
MyVariant.info provides stable access to gnomAD annotations.
"""

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# API endpoints
GNOMAD_API_URL = "https://gnomad.broadinstitute.org/api"
MYVARIANT_API_URL = "https://myvariant.info/v1"


class GnomADAPI:
    """
    Client for querying gnomAD population frequency data.
    
    Uses gnomAD GraphQL as primary source with MyVariant.info fallback.
    """

    def __init__(self, timeout: float = 30.0):
        self.timeout = timeout
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=self.timeout)
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    async def get_variant(
        self,
        chrom: str,
        pos: int,
        ref: str,
        alt: str,
        reference_genome: str = "GRCh38",
    ) -> dict[str, Any] | None:
        """
        Get variant population frequency from gnomAD.

        Tries gnomAD GraphQL first, falls back to MyVariant.info.

        Args:
            chrom: Chromosome (e.g., "1", "X")
            pos: Position (1-based)
            ref: Reference allele
            alt: Alternate allele
            reference_genome: GRCh37 or GRCh38

        Returns:
            Dict with allele frequencies or None if not found
        """
        # Normalize chromosome
        chrom = str(chrom).replace("chr", "")

        # Try gnomAD GraphQL first
        try:
            result = await self._query_gnomad_graphql(
                chrom, pos, ref, alt, reference_genome
            )
            if result:
                return result
        except Exception as e:
            logger.warning(f"gnomAD GraphQL failed: {e}, trying MyVariant.info")

        # Fallback to MyVariant.info
        try:
            result = await self._query_myvariant(chrom, pos, ref, alt)
            if result:
                return result
        except Exception as e:
            logger.error(f"MyVariant.info also failed: {e}")

        return None

    async def _query_gnomad_graphql(
        self,
        chrom: str,
        pos: int,
        ref: str,
        alt: str,
        reference_genome: str,
    ) -> dict[str, Any] | None:
        """Query gnomAD GraphQL API directly (v4 schema)."""
        client = await self._get_client()

        # Construct variant ID in gnomAD format: chr-pos-ref-alt
        variant_id = f"{chrom}-{pos}-{ref}-{alt}"
        
        # Select dataset based on reference genome
        if reference_genome == "GRCh38":
            dataset = "gnomad_r4"
        else:
            dataset = "gnomad_r2_1"  # GRCh37

        # GraphQL query for gnomAD v4 schema
        query = """
        query VariantInfo($variantId: String!, $dataset: DatasetId!) {
            variant(variantId: $variantId, dataset: $dataset) {
                variantId
                reference_genome
                chrom
                pos
                ref
                alt
                rsids
                exome {
                    ac
                    an
                    af
                    homozygote_count
                    populations {
                        id
                        ac
                        an
                    }
                }
                genome {
                    ac
                    an
                    af
                    homozygote_count
                    populations {
                        id
                        ac
                        an
                    }
                }
            }
        }
        """

        variables = {
            "variantId": variant_id,
            "dataset": dataset
        }

        try:
            response = await client.post(
                GNOMAD_API_URL,
                json={"query": query, "variables": variables}
            )
            response.raise_for_status()
            data = response.json()

            if "errors" in data:
                logger.warning(f"gnomAD GraphQL errors: {data['errors']}")
                return None

            variant_data = data.get("data", {}).get("variant")
            if not variant_data:
                return None

            return self._parse_gnomad_response(variant_data)

        except httpx.HTTPError as e:
            logger.error(f"gnomAD API error: {e}")
            raise

    def _parse_gnomad_response(self, data: dict) -> dict[str, Any]:
        """Parse gnomAD GraphQL response into standardized format."""
        result = {
            "variant_id": data.get("variantId"),
            "rsids": data.get("rsids", []),
            "reference_genome": data.get("reference_genome"),
            "source": "gnomad_graphql",
        }

        # Population ID mapping for gnomAD v4
        pop_names = {
            "afr": "African/African American",
            "ami": "Amish",
            "amr": "Latino/Admixed American",
            "asj": "Ashkenazi Jewish",
            "eas": "East Asian",
            "fin": "Finnish",
            "mid": "Middle Eastern",
            "nfe": "Non-Finnish European",
            "remaining": "Remaining",
            "sas": "South Asian",
        }

        # Process exome data
        if data.get("exome"):
            exome = data["exome"]
            result["exome"] = {
                "ac": exome.get("ac", 0),
                "an": exome.get("an", 0),
                "af": exome.get("af", 0),
                "homozygotes": exome.get("homozygote_count", 0),
            }
            
            # Parse populations
            populations = {}
            for pop in exome.get("populations", []):
                pop_id = pop.get("id", "").lower()
                ac = pop.get("ac", 0)
                an = pop.get("an", 0)
                af = ac / an if an > 0 else 0
                populations[pop_id] = {
                    "name": pop_names.get(pop_id, pop_id),
                    "ac": ac,
                    "an": an,
                    "af": af,
                }
            result["exome"]["populations"] = populations

        # Process genome data
        if data.get("genome"):
            genome = data["genome"]
            result["genome"] = {
                "ac": genome.get("ac", 0),
                "an": genome.get("an", 0),
                "af": genome.get("af", 0),
                "homozygotes": genome.get("homozygote_count", 0),
            }
            
            # Parse populations
            populations = {}
            for pop in genome.get("populations", []):
                pop_id = pop.get("id", "").lower()
                ac = pop.get("ac", 0)
                an = pop.get("an", 0)
                af = ac / an if an > 0 else 0
                populations[pop_id] = {
                    "name": pop_names.get(pop_id, pop_id),
                    "ac": ac,
                    "an": an,
                    "af": af,
                }
            result["genome"]["populations"] = populations

        # Calculate combined frequency (prefer exome, then genome)
        if result.get("exome", {}).get("af"):
            result["global_af"] = result["exome"]["af"]
            result["source_type"] = "exome"
        elif result.get("genome", {}).get("af"):
            result["global_af"] = result["genome"]["af"]
            result["source_type"] = "genome"
        else:
            result["global_af"] = 0
            result["source_type"] = "none"

        return result

    async def _query_myvariant(
        self,
        chrom: str,
        pos: int,
        ref: str,
        alt: str,
    ) -> dict[str, Any] | None:
        """Query MyVariant.info API as fallback."""
        client = await self._get_client()

        # Construct HGVS-style variant ID for MyVariant.info
        if len(ref) == 1 and len(alt) == 1:
            # SNV: chr1:g.12345A>G
            variant_id = f"chr{chrom}:g.{pos}{ref}>{alt}"
        elif len(ref) > len(alt):
            # Deletion
            deleted = ref[len(alt):]
            del_start = pos + len(alt)
            del_end = del_start + len(deleted) - 1
            if del_start == del_end:
                variant_id = f"chr{chrom}:g.{del_start}del"
            else:
                variant_id = f"chr{chrom}:g.{del_start}_{del_end}del"
        else:
            # Insertion
            inserted = alt[len(ref):]
            ins_pos = pos + len(ref) - 1
            variant_id = f"chr{chrom}:g.{ins_pos}_{ins_pos + 1}ins{inserted}"

        try:
            response = await client.get(
                f"{MYVARIANT_API_URL}/variant/{variant_id}",
                params={"fields": "gnomad_exome,gnomad_genome,dbsnp"}
            )
            
            if response.status_code == 404:
                return None
                
            response.raise_for_status()
            data = response.json()
            
            return self._parse_myvariant_response(data)

        except httpx.HTTPError as e:
            logger.error(f"MyVariant.info API error: {e}")
            raise

    def _parse_myvariant_response(self, data: dict) -> dict[str, Any]:
        """Parse MyVariant.info response into standardized format."""
        result = {
            "source": "myvariant",
        }
        
        # Get rsID
        if data.get("dbsnp", {}).get("rsid"):
            result["rsids"] = [data["dbsnp"]["rsid"]]
        
        # Process gnomAD exome data
        if data.get("gnomad_exome"):
            exome = data["gnomad_exome"]
            af = exome.get("af", {})
            
            result["exome"] = {
                "af": af.get("af", 0),
                "ac": exome.get("ac", {}).get("ac", 0),
                "an": exome.get("an", {}).get("an", 0),
                "homozygotes": exome.get("hom", {}).get("hom", 0),
            }
            
            # Population frequencies
            populations = {}
            pop_keys = ["afr", "amr", "asj", "eas", "fin", "nfe", "oth", "sas"]
            for pop in pop_keys:
                pop_af = af.get(f"af_{pop}", 0)
                if pop_af:
                    populations[pop] = {"af": pop_af}
            result["exome"]["populations"] = populations
        
        # Process gnomAD genome data
        if data.get("gnomad_genome"):
            genome = data["gnomad_genome"]
            af = genome.get("af", {})
            
            result["genome"] = {
                "af": af.get("af", 0),
                "ac": genome.get("ac", {}).get("ac", 0),
                "an": genome.get("an", {}).get("an", 0),
                "homozygotes": genome.get("hom", {}).get("hom", 0),
            }
        
        # Set global AF
        if result.get("exome", {}).get("af"):
            result["global_af"] = result["exome"]["af"]
            result["source_type"] = "exome"
        elif result.get("genome", {}).get("af"):
            result["global_af"] = result["genome"]["af"]
            result["source_type"] = "genome"
        else:
            result["global_af"] = 0
            result["source_type"] = "none"
        
        return result

    async def get_gene_constraint(self, gene_symbol: str) -> dict[str, Any] | None:
        """
        Get gene constraint metrics from gnomAD.
        
        Args:
            gene_symbol: Gene symbol (e.g., "BRCA1")
            
        Returns:
            Dict with pLI, LOEUF, o/e metrics
        """
        client = await self._get_client()
        
        query = """
        query GeneConstraint($gene_symbol: String!) {
            gene(gene_symbol: $gene_symbol, reference_genome: GRCh38) {
                symbol
                gene_id
                gnomad_constraint {
                    exp_lof
                    exp_mis
                    exp_syn
                    obs_lof
                    obs_mis
                    obs_syn
                    oe_lof
                    oe_lof_lower
                    oe_lof_upper
                    oe_mis
                    oe_mis_lower
                    oe_mis_upper
                    pLI
                    lof_z
                    mis_z
                }
            }
        }
        """
        
        try:
            response = await client.post(
                GNOMAD_API_URL,
                json={"query": query, "variables": {"gene_symbol": gene_symbol}}
            )
            response.raise_for_status()
            data = response.json()
            
            gene_data = data.get("data", {}).get("gene")
            if not gene_data:
                return None
            
            constraint = gene_data.get("gnomad_constraint")
            if not constraint:
                return None
            
            return {
                "gene_symbol": gene_data.get("symbol"),
                "gene_id": gene_data.get("gene_id"),
                "pLI": constraint.get("pLI"),
                "LOEUF": constraint.get("oe_lof_upper"),
                "oe_lof": constraint.get("oe_lof"),
                "oe_mis": constraint.get("oe_mis"),
                "lof_z": constraint.get("lof_z"),
                "mis_z": constraint.get("mis_z"),
                "constraint_interpretation": self._interpret_constraint(constraint),
            }
            
        except Exception as e:
            logger.error(f"Failed to get gene constraint: {e}")
            return None
    
    def _interpret_constraint(self, constraint: dict) -> str:
        """Interpret gene constraint metrics."""
        pli = constraint.get("pLI", 0)
        loeuf = constraint.get("oe_lof_upper", 1)
        
        if pli is None:
            return "unknown"
        
        if pli >= 0.9:
            return "highly_constrained"
        elif pli >= 0.5:
            return "moderately_constrained"
        elif loeuf and loeuf < 0.35:
            return "loss_of_function_intolerant"
        else:
            return "tolerant"

    @staticmethod
    def interpret_frequency(af: float | None) -> dict[str, Any]:
        """
        Interpret allele frequency for clinical significance.
        
        Uses ACMG/AMP criteria thresholds.
        
        Args:
            af: Allele frequency (0-1)
            
        Returns:
            Dict with interpretation and evidence codes
        """
        if af is None or af == 0:
            return {
                "category": "absent",
                "interpretation": "Not observed in population databases",
                "acmg_code": "PM2",
                "clinical_relevance": "Supports pathogenicity (moderate)",
            }
        
        if af > 0.05:  # >5%
            return {
                "category": "common",
                "interpretation": "Common variant",
                "acmg_code": "BA1",
                "clinical_relevance": "Standalone benign (very strong)",
            }
        
        if af > 0.01:  # 1-5%
            return {
                "category": "low_frequency",
                "interpretation": "Low frequency variant",
                "acmg_code": "BS1",
                "clinical_relevance": "Benign (strong)",
            }
        
        if af > 0.001:  # 0.1-1%
            return {
                "category": "rare",
                "interpretation": "Rare variant",
                "acmg_code": None,
                "clinical_relevance": "Frequency alone not sufficient for classification",
            }
        
        if af > 0.0001:  # 0.01-0.1%
            return {
                "category": "very_rare",
                "interpretation": "Very rare variant",
                "acmg_code": None,
                "clinical_relevance": "Consistent with pathogenicity for rare diseases",
            }
        
        # <0.01%
        return {
            "category": "ultra_rare",
            "interpretation": "Ultra-rare variant",
            "acmg_code": "PM2_supporting",
            "clinical_relevance": "Supports pathogenicity (supporting)",
        }


# Singleton instance
gnomad_api = GnomADAPI()
