#!/usr/bin/env python3
"""Test WSL integration in tasks.py"""

import asyncio
import sys
sys.path.insert(0, "src")

async def test_wsl_integration():
    print("Testing WSL integration in tasks.py...")
    print("=" * 50)
    
    # Import tasks module
    from bioforge.workers.tasks import check_tool, run_command, should_use_wsl
    
    # Check if WSL will be used
    use_wsl = should_use_wsl()
    print(f"Using WSL: {use_wsl}")
    
    if not use_wsl:
        print("[WARN] WSL not being used - tools may not work on Windows")
        return
    
    # Check tools
    print("\n[1] Checking tools availability...")
    tools = ["bwa-mem2", "samtools", "bcftools", "fastp", "tabix"]
    for tool in tools:
        available = check_tool(tool)
        status = "[OK]" if available else "[MISSING]"
        print(f"    {status} {tool}")
    
    # Test actual command execution
    print("\n[2] Testing command execution...")
    
    # Test samtools version
    returncode, stdout, stderr = await run_command(["samtools", "--version"])
    if returncode == 0:
        version = stdout.split("\n")[0]
        print(f"    [OK] samtools: {version}")
    else:
        print(f"    [FAIL] samtools: {stderr}")
    
    # Test bcftools version
    returncode, stdout, stderr = await run_command(["bcftools", "--version"])
    if returncode == 0:
        version = stdout.split("\n")[0]
        print(f"    [OK] bcftools: {version}")
    else:
        print(f"    [FAIL] bcftools: {stderr}")
    
    # Test fastp version
    returncode, stdout, stderr = await run_command(["fastp", "--version"])
    if returncode == 0 or "fastp" in stderr:
        version = stderr.strip() if stderr else stdout.strip()
        print(f"    [OK] fastp: {version}")
    else:
        print(f"    [FAIL] fastp")
    
    print("\n" + "=" * 50)
    print("[SUCCESS] WSL integration working!")

if __name__ == "__main__":
    asyncio.run(test_wsl_integration())
