"""Test gnomAD via gene query."""

import asyncio
import httpx
import json

GNOMAD_API = "https://gnomad.broadinstitute.org/api"


async def test_gene_variants():
    """Get variants for a gene."""
    
    # Query for variants in gene
    query = """
    query GeneVariants($gene_symbol: String!, $reference_genome: ReferenceGenomeId!) {
        gene(gene_symbol: $gene_symbol, reference_genome: $reference_genome) {
            symbol
            gene_id
            variants(dataset: gnomad_r4) {
                variant_id
                pos
                exome {
                    ac
                    an
                    af
                }
                genome {
                    ac
                    an
                    af
                }
            }
        }
    }
    """
    
    variables = {
        "gene_symbol": "PCSK9",
        "reference_genome": "GRCh38"
    }
    
    async with httpx.AsyncClient(timeout=60.0) as client:
        print("Testing gene query for PCSK9...")
        response = await client.post(
            GNOMAD_API,
            json={"query": query, "variables": variables}
        )
        
        print(f"Status: {response.status_code}")
        data = response.json()
        
        if "errors" in data:
            print(f"Errors: {data['errors']}")
        
        if data.get("data", {}).get("gene"):
            gene = data["data"]["gene"]
            print(f"Gene: {gene['symbol']} ({gene['gene_id']})")
            variants = gene.get("variants", [])
            print(f"Total variants: {len(variants)}")
            
            # Show first 3 variants
            for v in variants[:3]:
                print(f"  {v['variant_id']}")
                if v.get('exome'):
                    print(f"    Exome AF: {v['exome'].get('af')}")
                if v.get('genome'):
                    print(f"    Genome AF: {v['genome'].get('af')}")
            
            # Return first variant ID for testing
            if variants:
                return variants[0]['variant_id']
        else:
            print(f"Response: {json.dumps(data, indent=2)[:1000]}")
    
    return None


async def test_direct_variant(variant_id: str):
    """Test direct variant lookup."""
    
    query = """
    query Variant($variantId: String!, $dataset: DatasetId!) {
        variant(variantId: $variantId, dataset: $dataset) {
            variantId
            rsids
            exome {
                ac
                an
                af
            }
            genome {
                ac
                an
                af
            }
        }
    }
    """
    
    variables = {
        "variantId": variant_id,
        "dataset": "gnomad_r4"
    }
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        print(f"\nTesting direct lookup: {variant_id}...")
        response = await client.post(
            GNOMAD_API,
            json={"query": query, "variables": variables}
        )
        
        data = response.json()
        if data.get("data", {}).get("variant"):
            v = data["data"]["variant"]
            print(f"  Found! rsids: {v.get('rsids')}")
            if v.get('exome'):
                print(f"  Exome AF: {v['exome'].get('af')}")
            if v.get('genome'):
                print(f"  Genome AF: {v['genome'].get('af')}")
            return True
        else:
            print(f"  Not found: {data}")
            return False


async def main():
    variant_id = await test_gene_variants()
    if variant_id:
        await test_direct_variant(variant_id)


if __name__ == "__main__":
    asyncio.run(main())
