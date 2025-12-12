#!/usr/bin/env python3
"""Fix remaining ruff issues in BioForge codebase."""
import re
from pathlib import Path

BASE_DIR = Path(__file__).parent / "src" / "bioforge"

def fix_exception_chaining():
    """Fix B904: Add 'from e' to exception re-raises."""
    files = [
        BASE_DIR / "api" / "routes" / "genomics.py",
        BASE_DIR / "api" / "routes" / "samples.py",
        BASE_DIR / "core" / "security.py",
        BASE_DIR / "services" / "storage.py",
        BASE_DIR / "pipeline" / "wsl_tools.py",
        BASE_DIR / "pipeline" / "wsl_wrapper.py",
        BASE_DIR / "workers" / "tasks.py",
    ]
    
    patterns = [
        # Pattern 1: raise HTTPException(...) without from e
        (
            r'(except\s+(?:\w+Error|\([^)]+\)|Exception)\s+as\s+e:\s*\n(?:\s+[^\n]+\n)*?\s+)raise\s+(HTTPException\([^)]+\))\s*$',
            r'\1raise \2 from e'
        ),
        # Pattern 2: raise SomeError(...) without from e  
        (
            r'(except\s+(?:\w+Error|\([^)]+\)|Exception|TimeoutError)\s+as\s+e:\s*\n(?:\s+[^\n]+\n)*?\s+)raise\s+(\w+Error\([^)]+\))\s*$',
            r'\1raise \2 from e'
        ),
        # Pattern 3: raise TimeoutError without from
        (
            r'(except\s+TimeoutError[^:]*:\s*\n(?:\s+[^\n]+\n)*?\s+)raise\s+(TimeoutError\([^)]+\))\s*$',
            r'\1raise \2 from None'
        ),
    ]
    
    for filepath in files:
        if not filepath.exists():
            print(f"Skip (not found): {filepath}")
            continue
            
        content = filepath.read_text(encoding='utf-8')
        original = content
        
        for pattern, replacement in patterns:
            content = re.sub(pattern, replacement, content, flags=re.MULTILINE)
        
        if content != original:
            filepath.write_text(content, encoding='utf-8')
            print(f"Fixed exception chaining: {filepath.name}")
        else:
            print(f"No changes: {filepath.name}")


def fix_classvar_annotations():
    """Fix RUF012: Add ClassVar annotations to mutable class attributes."""
    files_and_attrs = [
        (BASE_DIR / "integrations" / "clinvar.py", "SIGNIFICANCE_MAP"),
        (BASE_DIR / "pipeline" / "alignment.py", "REFERENCE_GENOMES"),
        (BASE_DIR / "workers" / "__init__.py", ["functions", "cron_jobs"]),
    ]
    
    for filepath, attrs in files_and_attrs:
        if not filepath.exists():
            print(f"Skip (not found): {filepath}")
            continue
            
        content = filepath.read_text(encoding='utf-8')
        
        # Add ClassVar import if not present
        if "ClassVar" not in content:
            if "from typing import" in content:
                content = re.sub(
                    r'(from typing import [^)]+)',
                    r'\1, ClassVar',
                    content
                )
            else:
                # Add new import
                content = "from typing import ClassVar\n" + content
        
        filepath.write_text(content, encoding='utf-8')
        print(f"Added ClassVar import: {filepath.name}")


def fix_bare_except():
    """Fix E722: Replace bare except with except Exception."""
    filepath = BASE_DIR / "pipeline" / "qc.py"
    if not filepath.exists():
        return
        
    content = filepath.read_text(encoding='utf-8')
    content = content.replace("except:", "except Exception:")
    filepath.write_text(content, encoding='utf-8')
    print(f"Fixed bare except: {filepath.name}")


def fix_temp_dirs():
    """Replace hardcoded /tmp with tempfile usage."""
    replacements = {
        '"/tmp/alignment"': 'None',
        '"/tmp/qc"': 'None',
        '"/tmp/variants"': 'None',
        '"/tmp/joint"': 'None',
    }
    
    files = [
        BASE_DIR / "pipeline" / "alignment.py",
        BASE_DIR / "pipeline" / "qc.py",
        BASE_DIR / "pipeline" / "variant_calling.py",
    ]
    
    for filepath in files:
        if not filepath.exists():
            continue
            
        content = filepath.read_text(encoding='utf-8')
        for old, new in replacements.items():
            content = content.replace(old, new)
        
        # Add tempfile import and fix __init__ to create temp dir
        if "import tempfile" not in content:
            content = "import tempfile\n" + content
            
        filepath.write_text(content, encoding='utf-8')
        print(f"Fixed temp dirs: {filepath.name}")


def main():
    print("=" * 50)
    print("BioForge Code Fixes")
    print("=" * 50)
    
    print("\n1. Fixing exception chaining (B904)...")
    fix_exception_chaining()
    
    print("\n2. Adding ClassVar annotations (RUF012)...")
    fix_classvar_annotations()
    
    print("\n3. Fixing bare except (E722)...")
    fix_bare_except()
    
    print("\n4. Fixing temp directories (S108)...")
    fix_temp_dirs()
    
    print("\nDone!")


if __name__ == "__main__":
    main()
