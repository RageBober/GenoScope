"""Test gnomAD v4 GraphQL API to find correct schema."""

import asyncio
import httpx

GNOMAD_API = "https://gnomad.broadinstitute.org/api"


async def test_variant_query():
    """Test variant query with v4 schema."""
    
    # Query for gnomad_r4 dataset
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
    
    # Test with a known common variant
    variables = {
        "variantId": "1-55505647-G-A",  # Common variant
        "dataset": "gnomad_r4"
    }
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        print("Testing gnomad_r4 dataset...")
        response = await client.post(
            GNOMAD_API,
            json={"query": query, "variables": variables}
        )
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:2000]}")
        
        if response.status_code != 200:
            # Try without dataset parameter
            print("\n\nTrying simpler query...")
            simple_query = """
            {
                variant(variantId: "1-55505647-G-A", dataset: gnomad_r4) {
                    variantId
                    chrom
                    pos
                    ref
                    alt
                }
            }
            """
            response2 = await client.post(
                GNOMAD_API,
                json={"query": simple_query}
            )
            print(f"Status: {response2.status_code}")
            print(f"Response: {response2.text[:2000]}")


async def test_introspection():
    """Get available datasets."""
    query = """
    {
        __type(name: "DatasetId") {
            enumValues {
                name
            }
        }
    }
    """
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        print("\n\nGetting available datasets...")
        response = await client.post(
            GNOMAD_API,
            json={"query": query}
        )
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:2000]}")


if __name__ == "__main__":
    asyncio.run(test_variant_query())
    asyncio.run(test_introspection())
