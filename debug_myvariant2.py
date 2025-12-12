#!/usr/bin/env python3
"""Debug MyVariant.info query format."""

import httpx
import asyncio

MYVARIANT_API_URL = "https://myvariant.info/v1"

async def main():
    async with httpx.AsyncClient(timeout=30.0) as client:
        # First, get metadata about what fields are available
        print("Getting MyVariant.info metadata...")
        response = await client.get(f"{MYVARIANT_API_URL}/metadata/fields")
        if response.status_code == 200:
            data = response.json()
            # Find gnomad and chrom fields
            for key in data:
                if "gnomad" in key.lower() or key.startswith("chrom") or key.startswith("vcf"):
                    print(f"  {key}")
        
        print()
        
        # Test query with known rsID first
        print("Testing direct variant lookup by rsID...")
        response = await client.get(
            f"{MYVARIANT_API_URL}/variant/rs1800497",
            params={"fields": "_id,chrom,gnomad_exome.af.af,gnomad_exome.chrom,gnomad_exome.pos"}
        )
        if response.status_code == 200:
            data = response.json()
            print(f"  _id: {data.get('_id')}")
            print(f"  chrom: {data.get('chrom')}")
            if 'gnomad_exome' in data:
                ge = data['gnomad_exome']
                print(f"  gnomad_exome.chrom: {ge.get('chrom')}")
                print(f"  gnomad_exome.pos: {ge.get('pos')}")
                print(f"  gnomad_exome.af: {ge.get('af')}")
        
        print()
        
        # Now try to query by that known position
        print("Testing query by position from rs1800497 data...")
        # From rs1800497: chr11:113400106
        queries = [
            'gnomad_exome.chrom:11 AND gnomad_exome.pos:113400106',
            'chrom:11 AND hg19.start:113400106',
            '_id:rs1800497',
        ]
        
        for q in queries:
            print(f"\n  Query: {q}")
            response = await client.get(
                f"{MYVARIANT_API_URL}/query",
                params={"q": q, "fields": "_id,gnomad_exome.af.af", "size": 3}
            )
            if response.status_code == 200:
                data = response.json()
                print(f"  Hits: {data.get('total', 0)}")
                for hit in data.get("hits", [])[:3]:
                    print(f"    - {hit.get('_id')}")

if __name__ == "__main__":
    asyncio.run(main())
