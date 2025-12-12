"""Test gnomAD v4 GraphQL API with known variants."""

import asyncio
import httpx
import json

GNOMAD_API = "https://gnomad.broadinstitute.org/api"


async def test_variant(variant_id: str, dataset: str = "gnomad_r4"):
    """Test single variant query."""
    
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
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            GNOMAD_API,
            json={"query": query, "variables": variables}
        )
        
        data = response.json()
        if data.get("data", {}).get("variant"):
            return data["data"]["variant"]
        else:
            return None


async def main():
    # Test with known variants
    test_variants = [
        # Common SNPs
        ("1-55505647-G-A", "gnomad_r4"),
        ("17-43094464-G-A", "gnomad_r4"),  # BRCA1 region
        ("13-32315086-G-A", "gnomad_r4"),  # BRCA2 region
        # Try v3
        ("1-55505647-G-A", "gnomad_r3"),
        # Try GRCh38 coordinates - BRCA1 known pathogenic
        ("17-43045712-G-A", "gnomad_r4"),  # GRCh38 coords
        # rs number style
        ("17-43124030-TC-T", "gnomad_r4"),
    ]
    
    for variant_id, dataset in test_variants:
        print(f"\nTesting {variant_id} in {dataset}...")
        result = await test_variant(variant_id, dataset)
        
        if result:
            print(f"  FOUND!")
            print(f"  rsids: {result.get('rsids')}")
            if result.get('exome'):
                print(f"  Exome AF: {result['exome'].get('af')}")
            if result.get('genome'):
                print(f"  Genome AF: {result['genome'].get('af')}")
        else:
            print(f"  Not found")


if __name__ == "__main__":
    asyncio.run(main())
