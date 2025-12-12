#!/usr/bin/env python3
"""
Test to verify what actually works in BioForge MVP.
"""

import asyncio
import sys
import os

sys.path.insert(0, "src")


async def test_rust_core():
    """Test bioforge_core Rust library."""
    print("\n[1] RUST CORE (FASTQ/VCF Processing)")
    print("-" * 50)
    
    try:
        import bioforge_core
        print(f"   [OK] Version: {bioforge_core.__version__}")
        
        # Test FASTQ stats
        stats = bioforge_core.calculate_stats("data/samples/test_sample_R1.fastq")
        print(f"   [OK] FASTQ stats: {stats.total_reads} reads, GC={stats.gc_content:.1f}%, Q={stats.mean_quality:.1f}")
        
        # Test VCF stats
        if os.path.exists("data/samples/test.vcf"):
            vcf_stats = bioforge_core.calculate_vcf_stats("data/samples/test.vcf")
            print(f"   [OK] VCF stats: {vcf_stats.total_variants} variants")
        
        return True
    except Exception as e:
        print(f"   [FAIL] {e}")
        return False


def test_external_tools():
    """Test external bioinformatics tools."""
    print("\n[2] EXTERNAL TOOLS")
    print("-" * 50)
    
    import shutil
    
    tools = {
        "bwa-mem2": "BWA-MEM2 aligner",
        "bwa": "BWA aligner (fallback)",
        "samtools": "SAM/BAM tools",
        "bcftools": "VCF tools",
        "gatk": "GATK toolkit",
        "fastp": "FASTQ QC",
        "tabix": "VCF indexing",
    }
    
    found = 0
    for tool, desc in tools.items():
        path = shutil.which(tool)
        if path:
            print(f"   [OK] {tool}: {path}")
            found += 1
        else:
            print(f"   [MISSING] {tool}: {desc}")
    
    return found >= 3  # Need at least bwa/samtools/bcftools


async def test_clinvar_api():
    """Test ClinVar API."""
    print("\n[3] CLINVAR API")
    print("-" * 50)
    
    try:
        from bioforge.integrations.clinvar import clinvar_api
        
        # Test known variant
        result = await clinvar_api.get_by_rsid("rs80357914")
        
        if result:
            print(f"   [OK] Found: {result.get('title', 'N/A')}")
            print(f"   [OK] Significance: {result.get('clinical_significance', 'N/A')}")
            await clinvar_api.close()
            return True
        else:
            print("   [WARN] Variant not found (API may be rate limited)")
            return False
            
    except Exception as e:
        print(f"   [FAIL] {e}")
        return False


async def test_gnomad_api():
    """Test gnomAD API."""
    print("\n[4] GNOMAD API")
    print("-" * 50)
    
    try:
        from bioforge.integrations.gnomad import gnomad_api
        
        # Test known common variant
        result = await gnomad_api.get_variant("1", 55505647, "G", "A")
        
        if result:
            print(f"   [OK] Found: AF={result.get('global_af', 'N/A')}")
            await gnomad_api.close()
            return True
        else:
            print("   [WARN] gnomAD API returned no data (schema may have changed)")
            return False
            
    except Exception as e:
        print(f"   [FAIL] {e}")
        return False


def test_file_validator():
    """Test file validation."""
    print("\n[5] FILE VALIDATION")
    print("-" * 50)
    
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "validators", 
            "src/bioforge/pipeline/validators.py"
        )
        validators = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(validators)
        
        result = validators.validate_file("data/samples/test_sample_R1.fastq")
        print(f"   [OK] Status: {result.status.value}")
        print(f"   [OK] Reads: {result.details.get('total_reads', 'N/A')}")
        return result.is_valid
        
    except Exception as e:
        print(f"   [FAIL] {e}")
        return False


def test_api_structure():
    """Test API endpoints exist."""
    print("\n[6] API STRUCTURE")
    print("-" * 50)
    
    required_files = [
        "src/bioforge/api/routes/auth.py",
        "src/bioforge/api/routes/projects.py",
        "src/bioforge/api/routes/samples.py",
        "src/bioforge/api/routes/jobs.py",
        "src/bioforge/api/routes/variants.py",
        "src/bioforge/api/routes/health.py",
    ]
    
    all_exist = True
    for f in required_files:
        if os.path.exists(f):
            print(f"   [OK] {f}")
        else:
            print(f"   [MISSING] {f}")
            all_exist = False
    
    return all_exist


def test_worker_tasks():
    """Test worker tasks are defined."""
    print("\n[7] PIPELINE TASKS")
    print("-" * 50)
    
    tasks_file = "src/bioforge/workers/tasks.py"
    if not os.path.exists(tasks_file):
        print(f"   [MISSING] {tasks_file}")
        return False
    
    with open(tasks_file) as f:
        content = f.read()
    
    required_tasks = [
        "run_alignment",
        "run_variant_calling", 
        "run_qc",
        "run_full_pipeline",
    ]
    
    found = 0
    for task in required_tasks:
        if f"async def {task}" in content:
            print(f"   [OK] {task}")
            found += 1
        else:
            print(f"   [MISSING] {task}")
    
    return found == len(required_tasks)


async def main():
    print("=" * 60)
    print("BioForge MVP Functionality Audit")
    print("=" * 60)
    
    results = {}
    
    # Sync tests
    results["rust_core"] = await test_rust_core()
    results["external_tools"] = test_external_tools()
    results["file_validator"] = test_file_validator()
    results["api_structure"] = test_api_structure()
    results["worker_tasks"] = test_worker_tasks()
    
    # Async tests
    results["clinvar_api"] = await test_clinvar_api()
    results["gnomad_api"] = await test_gnomad_api()
    
    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    
    for name, status in results.items():
        icon = "[OK]" if status else "[FAIL]"
        print(f"   {icon} {name}")
    
    print(f"\nPassed: {passed}/{total}")
    
    return 0 if passed == total else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
