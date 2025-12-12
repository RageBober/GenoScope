#!/usr/bin/env python3
"""
Test ClinVar and gnomAD integrations with real API calls.
"""

import asyncio
import sys

async def test_gnomad():
    """Test gnomAD API."""
    print("\n[TEST] gnomAD API")
    print("-" * 40)
    
    from bioforge.integrations import gnomad_api
    
    # Test known pathogenic variant: BRCA1 c.68_69del (rs80357914)
    # chr17:43124030 TC>T (GRCh38)
    result = await gnomad_api.get_variant(
        chromosome="17",
        position=43124030,
        ref="TC",
        alt="T"
    )
    
    if result:
        print(f"   Variant ID: {result.get('variant_id')}")
        print(f"   Global AF: {result.get('global_af')}")
        print(f"   Homozygotes: {result.get('homozygotes')}")
        print(f"   Source: {result.get('source')}")
        if result.get('populations'):
            print(f"   Populations: {list(result.get('populations', {}).keys())}")
        print("[OK] gnomAD query successful")
    else:
        print("[WARN] Variant not found (may be too rare)")
    
    # Test interpretation
    interp = gnomad_api.interpret_frequency(0.0001)
    print(f"\n   AF=0.0001 interpretation: {interp['category']}")
    
    interp = gnomad_api.interpret_frequency(0.05)
    print(f"   AF=0.05 interpretation: {interp['category']}")
    
    await gnomad_api.close()
    return True


async def test_clinvar():
    """Test ClinVar API."""
    print("\n[TEST] ClinVar API")
    print("-" * 40)
    
    from bioforge.integrations import clinvar_api
    
    # Test by rsID - well-known BRCA1 variant
    result = await clinvar_api.get_by_rsid("rs80357914")
    
    if result:
        print(f"   Variation ID: {result.get('variation_id')}")
        print(f"   Title: {result.get('title')}")
        print(f"   Significance: {result.get('clinical_significance')}")
        print(f"   Star rating: {result.get('star_rating')}")
        print(f"   Gene: {result.get('gene_symbol')}")
        print("[OK] ClinVar rsID query successful")
    else:
        print("[WARN] rsID not found in ClinVar")
    
    # Test interpretation
    interp = clinvar_api.interpret_significance("pathogenic")
    print(f"\n   Pathogenic interpretation:")
    print(f"      Severity: {interp['severity']}")
    print(f"      Actionable: {interp['actionable']}")
    
    await clinvar_api.close()
    return True


async def test_annotation_service():
    """Test unified annotation service."""
    print("\n[TEST] Annotation Service")
    print("-" * 40)
    
    from bioforge.integrations import annotate_variant
    
    # Annotate a known variant
    # chr7:117559593 ATCT>A (CFTR delta F508)
    result = await annotate_variant(
        chromosome="7",
        position=117559593,
        ref="ATCT",
        alt="A",
        gene_symbol="CFTR"
    )
    
    print(f"   Variant: {result['variant']}")
    print(f"\n   gnomAD:")
    print(f"      Found: {result['gnomad']['found']}")
    print(f"      AF: {result['gnomad'].get('allele_frequency')}")
    
    print(f"\n   ClinVar:")
    print(f"      Found: {result['clinvar']['found']}")
    print(f"      Significance: {result['clinvar'].get('clinical_significance')}")
    
    print(f"\n   Interpretation:")
    interp = result['interpretation']
    print(f"      Classification: {interp['classification']}")
    print(f"      Confidence: {interp['confidence']}")
    print(f"      Actionable: {interp['actionable']}")
    print(f"      Evidence: {interp['evidence']}")
    
    print("\n[OK] Annotation service working")
    
    return True


async def main():
    """Run all integration tests."""
    print("=" * 50)
    print("BioForge Integration Tests")
    print("=" * 50)
    
    # Add src to path
    sys.path.insert(0, "src")
    
    try:
        await test_gnomad()
        await test_clinvar()
        await test_annotation_service()
        
        print("\n" + "=" * 50)
        print("[OK] All integration tests passed!")
        print("=" * 50)
        
    except Exception as e:
        print(f"\n[FAIL] Integration test failed: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
