#!/usr/bin/env python3
"""Debug MyVariant.info API format."""

import httpx
import asyncio

MYVARIANT_API_URL = "https://myvariant.info/v1"

async def main():
    async with httpx.AsyncClient() as client:
        # Test 1: rs1800497 by rsid
        print("Testing MyVariant.info by rsID...")
        response = await client.get(
            f"{MYVARIANT_API_URL}/variant/rs1800497",
            params={"fields": "gnomad_exome,gnomad_genome,dbsnp"}
        )
        print(f"Status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"Keys: {list(data.keys())}")
            if "gnomad_exome" in data:
                print(f"gnomad_exome keys: {list(data['gnomad_exome'].keys())}")
        
        print()
        
        # Test 2: HGVS format
        print("Testing HGVS format...")
        # Try different HGVS formats
        test_ids = [
            "chr11:g.113400106C>T",  # standard
            "chr11:g.113400106G>A",  # maybe it's the other strand?
        ]
        
        for vid in test_ids:
            response = await client.get(
                f"{MYVARIANT_API_URL}/variant/{vid}",
                params={"fields": "gnomad_exome"}
            )
            print(f"  {vid}: {response.status_code}")
        
        print()
        
        # Test 3: Query by position
        print("Testing query by position...")
        response = await client.get(
            f"{MYVARIANT_API_URL}/query",
            params={
                "q": "chrom:11 AND vcf.position:113400106",
                "fields": "gnomad_exome.af.af,dbsnp.rsid",
                "size": 5
            }
        )
        print(f"Status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"Hits: {data.get('total', 0)}")
            for hit in data.get("hits", [])[:3]:
                print(f"  - {hit.get('_id')}: {hit.get('dbsnp', {}).get('rsid')}")

if __name__ == "__main__":
    asyncio.run(main())
