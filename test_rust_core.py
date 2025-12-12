#!/usr/bin/env python3
"""Test bioforge_core Rust library."""

import sys

try:
    import bioforge_core
    print("[OK] bioforge_core imported successfully!")
    print(f"   Version: {bioforge_core.__version__}")
    print(f"   Available: {[x for x in dir(bioforge_core) if not x.startswith('_')]}")
    
    # Test FASTQ stats on test file
    import os
    test_file = "data/samples/test_sample_R1.fastq"
    if os.path.exists(test_file):
        print(f"\n[TEST] Testing on {test_file}...")
        stats = bioforge_core.calculate_stats(test_file)
        print(f"   Total reads: {stats.total_reads}")
        print(f"   Total bases: {stats.total_bases}")
        print(f"   Mean length: {stats.mean_length:.1f}")
        print(f"   GC content: {stats.gc_content:.1f}%")
        print(f"   Mean quality: {stats.mean_quality:.1f}")
    else:
        print(f"\n[WARN] Test file not found: {test_file}")
        
except ImportError as e:
    print(f"[FAIL] Failed to import bioforge_core: {e}")
    sys.exit(1)
except Exception as e:
    print(f"[FAIL] Error: {e}")
    sys.exit(1)

print("\n[OK] All tests passed!")
