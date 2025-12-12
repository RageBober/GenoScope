"""Test updated gnomAD integration."""

import asyncio
import sys
sys.path.insert(0, "src")

from bioforge.integrations.gnomad import gnomad_api, GnomADAPI


async def main():
    print("Testing updated gnomAD integration...")
    print("=" * 60)
    
    # Test 1: Known variant from PCSK9 gene
    print("\n[1] Testing variant 1-55039765-A-G (PCSK9)...")
    result = await gnomad_api.get_variant("1", 55039765, "A", "G")
    
    if result:
        print(f"   [OK] Found!")
        print(f"   Variant ID: {result.get('variant_id')}")
        print(f"   Global AF: {result.get('global_af')}")
        print(f"   Source: {result.get('source')}/{result.get('source_type')}")
        if result.get('exome'):
            print(f"   Exome AC/AN: {result['exome'].get('ac')}/{result['exome'].get('an')}")
    else:
        print("   [FAIL] Not found")
    
    # Test 2: Gene constraint
    print("\n[2] Testing gene constraint for BRCA1...")
    constraint = await gnomad_api.get_gene_constraint("BRCA1")
    
    if constraint:
        print(f"   [OK] Found!")
        print(f"   pLI: {constraint.get('pLI')}")
        print(f"   LOEUF: {constraint.get('LOEUF')}")
        print(f"   Interpretation: {constraint.get('constraint_interpretation')}")
    else:
        print("   [FAIL] Not found")
    
    # Test 3: Frequency interpretation
    print("\n[3] Testing frequency interpretation...")
    test_freqs = [0.1, 0.02, 0.005, 0.0005, 0.00001, 0, None]
    
    for freq in test_freqs:
        interp = GnomADAPI.interpret_frequency(freq)
        print(f"   AF={freq}: {interp['category']} - {interp.get('acmg_code', 'N/A')}")
    
    # Test 4: MyVariant.info fallback with invalid gnomAD variant
    print("\n[4] Testing MyVariant.info fallback...")
    # This should fall back to MyVariant.info
    result2 = await gnomad_api.get_variant("7", 140453136, "A", "T")  # BRAF V600E
    
    if result2:
        print(f"   [OK] Found via {result2.get('source')}")
        print(f"   Global AF: {result2.get('global_af')}")
    else:
        print("   [FAIL] Not found in either source")
    
    await gnomad_api.close()
    
    print("\n" + "=" * 60)
    print("gnomAD integration tests complete!")


if __name__ == "__main__":
    asyncio.run(main())
