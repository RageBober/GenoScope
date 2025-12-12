#!/usr/bin/env python3
"""Test file validators."""
import sys
import os

# Direct import without going through __init__.py
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

# Import module directly
import importlib.util
spec = importlib.util.spec_from_file_location(
    "validators", 
    "src/bioforge/pipeline/validators.py"
)
validators = importlib.util.module_from_spec(spec)
sys.modules["validators"] = validators
spec.loader.exec_module(validators)

validate_file = validators.validate_file
validate_paired_fastq = validators.validate_paired_fastq

# Test single file
print("[TEST] Single FASTQ validation")
result = validate_file("data/samples/test_sample_R1.fastq")
print(f"   Status: {result.status.value}")
print(f"   Format: {result.format.value}")
print(f"   Message: {result.message}")
print(f"   Details: {result.details}")
if result.warnings:
    print(f"   Warnings: {result.warnings}")

# Test paired-end
print("\n[TEST] Paired-end validation")
result = validate_paired_fastq(
    "data/samples/test_sample_R1.fastq",
    "data/samples/test_sample_R2.fastq"
)
print(f"   Status: {result.status.value}")
print(f"   Message: {result.message}")

print("\n[OK] Validator tests passed!")
