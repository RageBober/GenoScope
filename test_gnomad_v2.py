#!/usr/bin/env python3
"""Test updated gnomAD integration with GRCh37 coordinates."""

import asyncio
import sys
sys.path.insert(0, "src")

async def main():
    from bioforge.integrations.gnomad import gnomad_api
    
    print("Testing gnomAD API (with MyVariant.info fallback)...")
    print("=" * 60)
    print("Note: MyVariant.info uses GRCh37/hg19 coordinates")
    
    # Test 1: rs1800497 in GRCh37 coordinates (from MyVariant.info)
    # MyVariant.info shows: chr11:g.113270828G>A
    print("\n[1] Testing rs1800497 (DRD2 Taq1A) - GRCh37 coords")
    result = await gnomad_api.get_variant("11", 113270828, "G", "A")
    if result:
        print(f"   [OK] Source: {result.get('source')}")
        print(f"   Global AF: {result.get('global_af')}")
        print(f"   RSIDs: {result.get('rsids')}")
        interp = gnomad_api.interpret_frequency(result.get('global_af'))
        print(f"   Classification: {interp['classification']}")
    else:
        print("   [FAIL] NOT FOUND")
    
    # Test 2: Another known variant - rs7412 (APOE e2)
    # GRCh37: chr19:45412079 C>T
    print("\n[2] Testing rs7412 (APOE e2) - GRCh37 coords")
    result = await gnomad_api.get_variant("19", 45412079, "C", "T")
    if result:
        print(f"   [OK] Source: {result.get('source')}")
        print(f"   Global AF: {result.get('global_af')}")
        interp = gnomad_api.interpret_frequency(result.get('global_af'))
        print(f"   Classification: {interp['classification']}")
        if result.get('populations'):
            print(f"   Populations: {list(result['populations'].keys())[:5]}...")
    else:
        print("   [FAIL] NOT FOUND")
    
    # Test 3: Gene constraint (uses GRCh38, should work)
    print("\n[3] Testing gene constraint: BRCA1")
    constraint = await gnomad_api.get_gene_constraint("BRCA1")
    if constraint:
        print(f"   [OK] Gene: {constraint.get('symbol')}")
        print(f"   pLI: {constraint.get('pLI'):.2e}")
        print(f"   LOEUF: {constraint.get('loeuf'):.3f}")
    else:
        print("   [FAIL] Failed to get constraint")
    
    # Test 4: BRCA2 gene constraint
    print("\n[4] Testing gene constraint: BRCA2")
    constraint = await gnomad_api.get_gene_constraint("BRCA2")
    if constraint:
        print(f"   [OK] Gene: {constraint.get('symbol')}")
        print(f"   pLI: {constraint.get('pLI'):.2e}")
        print(f"   LOEUF: {constraint.get('loeuf'):.3f}")
    else:
        print("   [FAIL] Failed to get constraint")
    
    # Test 5: Frequency interpretation
    print("\n[5] Testing frequency interpretation:")
    test_afs = [0.15, 0.03, 0.005, 0.0003, 0.00001, None]
    for af in test_afs:
        interp = gnomad_api.interpret_frequency(af)
        af_str = f"{af:.6f}" if af else "None"
        print(f"   AF={af_str}: {interp['category']} -> {interp['classification']}")
    
    await gnomad_api.close()
    print("\n" + "=" * 60)
    print("Tests completed!")


if __name__ == "__main__":
    asyncio.run(main())
