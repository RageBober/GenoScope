"""WSL Bioinformatics Tools Integration.

This module provides wrappers to call bioinformatics tools installed in WSL
from Windows Python code.
"""

import asyncio
import logging
import shlex
import subprocess
from pathlib import Path

from bioforge.pipeline.subprocess_security import (
    ALLOWED_TOOLS,
    SubprocessSecurityError,
)


logger = logging.getLogger("bioforge.wsl")

# Conda environment with biotools
CONDA_ENV = "biotools"
# Conda environment with biotools
CONDA_ENV = "biotools"
WSL_DISTRO = "Ubuntu"

# WSL-specific allowed tools (bioinformatics tools that run in WSL)
WSL_ALLOWED_TOOLS = ALLOWED_TOOLS | frozenset(
    {
        "which",
        "conda",
        "source",  # Shell utilities needed for WSL
    }
)


def validate_wsl_tool(tool: str) -> str:
    """Validate that a tool is allowed for WSL execution.

    Args:
        tool: Tool name to validate

    Returns:
        Validated tool name

    Raises:
        SubprocessSecurityError: If tool is not in the allowed list
    """
    tool_name = Path(tool).name
    if tool_name not in WSL_ALLOWED_TOOLS:
        raise SubprocessSecurityError(
            f"Tool '{tool_name}' is not allowed for WSL execution. "
            f"Allowed tools: {', '.join(sorted(WSL_ALLOWED_TOOLS))}"
        )
    return tool_name


def is_wsl_available() -> bool:
    """Check if WSL is available."""
    try:
        result = subprocess.run(
            ["wsl", "--list", "--quiet"],
            capture_output=True,
            timeout=5,
        )
        return result.returncode == 0
    except Exception:
        return False


def windows_to_wsl_path(windows_path: str | Path) -> str:
    """Convert Windows path to WSL path.

    Example: C:\\Users\\Compic\\data -> /mnt/c/Users/Compic/data
    """
    path = Path(windows_path).resolve()

    # Get drive letter and rest of path
    drive = path.drive.lower().rstrip(":")
    rest = str(path)[len(path.drive) :].replace("\\", "/")

    return f"/mnt/{drive}{rest}"


def wsl_to_windows_path(wsl_path: str) -> Path:
    """Convert WSL path to Windows path.

    Example: /mnt/c/Users/Compic/data -> C:\\Users\\Compic\\data
    """
    if wsl_path.startswith("/mnt/"):
        parts = wsl_path[5:].split("/", 1)
        drive = parts[0].upper() + ":"
        rest = parts[1] if len(parts) > 1 else ""
        return Path(drive) / rest.replace("/", "\\")

    # For WSL-native paths, return as-is (they won't be accessible from Windows)
    return Path(wsl_path)


def get_tool_command(tool: str) -> list[str]:
    """Get command to run a tool via WSL with conda environment.

    Args:
        tool: Tool name (bwa-mem2, samtools, etc.)

    Returns:
        Command prefix to use with subprocess
    """
    return [
        "wsl",
        "-d",
        WSL_DISTRO,
        "--",
        "bash",
        "-c",
        f"source ~/miniforge3/etc/profile.d/conda.sh && conda activate {CONDA_ENV} && {tool}",
    ]


async def run_wsl_command(
    tool: str,
    args: list[str],
    cwd: Path | None = None,
    timeout: int = 3600,
    input_data: bytes | None = None,
) -> tuple[int, str, str]:
    """Run a bioinformatics tool via WSL asynchronously.

    Args:
        tool: Tool name (bwa-mem2, samtools, bcftools, fastp, tabix)
        args: Arguments to pass to the tool
        cwd: Working directory (Windows path, will be converted)
        timeout: Timeout in seconds
        input_data: Optional stdin data

    Returns:
        Tuple of (return_code, stdout, stderr)

    Raises:
        SubprocessSecurityError: If tool is not in the allowed list
    """
    # Validate tool for security (S603/S607)
    validate_wsl_tool(tool)

    # Convert any Windows paths in args to WSL paths
    converted_args = []
    for arg in args:
        if isinstance(arg, (str, Path)):
            arg_str = str(arg)
            # Check if it looks like a Windows path
            if len(arg_str) > 2 and arg_str[1] == ":" and arg_str[2] in "\\/":
                converted_args.append(windows_to_wsl_path(arg_str))
            elif Path(arg_str).exists():
                # It's an existing file, convert it
                converted_args.append(windows_to_wsl_path(arg_str))
            else:
                converted_args.append(arg_str)
        else:
            converted_args.append(str(arg))

    # Build the full command - use shlex.quote for proper shell escaping (S603)
    args_str = " ".join(shlex.quote(a) for a in converted_args)
    bash_cmd = f"source ~/miniforge3/etc/profile.d/conda.sh && conda activate {CONDA_ENV} && {tool} {args_str}"

    cmd = ["wsl", "-d", WSL_DISTRO, "--", "bash", "-c", bash_cmd]

    logger.info(f"Running WSL command: {tool} {args_str[:100]}...")

    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        stdin=asyncio.subprocess.PIPE if input_data else None,
    )

    try:
        stdout, stderr = await asyncio.wait_for(
            process.communicate(input=input_data),
            timeout=timeout,
        )
        return (
            process.returncode or 0,
            stdout.decode("utf-8", errors="replace") if stdout else "",
            stderr.decode("utf-8", errors="replace") if stderr else "",
        )
    except TimeoutError as err:
        process.kill()
        raise TimeoutError(f"Command timed out after {timeout}s: {tool}") from err


def run_wsl_command_sync(
    tool: str,
    args: list[str],
    cwd: Path | None = None,
    timeout: int = 3600,
    input_data: bytes | None = None,
) -> tuple[int, str, str]:
    """Synchronous version of run_wsl_command."""
    return asyncio.run(run_wsl_command(tool, args, cwd, timeout, input_data))


def check_wsl_tool(tool: str) -> bool:
    """Check if a tool is available in WSL conda environment."""
    try:
        # Validate tool for security (S603)
        validated_tool = validate_wsl_tool(tool)
        bash_cmd = f"source ~/miniforge3/etc/profile.d/conda.sh && conda activate {CONDA_ENV} && which {validated_tool}"
        result = subprocess.run(
            ["wsl", "-d", WSL_DISTRO, "--", "bash", "-c", bash_cmd],
            capture_output=True,
            timeout=10,
        )
        return result.returncode == 0
    except SubprocessSecurityError:
        return False
    except Exception:
        return False


def get_available_tools() -> dict[str, bool]:
    """Get availability status of all bioinformatics tools."""
    tools = ["bwa-mem2", "bwa", "samtools", "bcftools", "fastp", "tabix", "gatk"]
    return {tool: check_wsl_tool(tool) for tool in tools}


# Convenience functions for common tools
async def run_bwa_mem2(args: list[str], **kwargs) -> tuple[int, str, str]:
    """Run bwa-mem2 alignment."""
    return await run_wsl_command("bwa-mem2", args, **kwargs)


async def run_samtools(args: list[str], **kwargs) -> tuple[int, str, str]:
    """Run samtools."""
    return await run_wsl_command("samtools", args, **kwargs)


async def run_bcftools(args: list[str], **kwargs) -> tuple[int, str, str]:
    """Run bcftools."""
    return await run_wsl_command("bcftools", args, **kwargs)


async def run_fastp(args: list[str], **kwargs) -> tuple[int, str, str]:
    """Run fastp QC."""
    return await run_wsl_command("fastp", args, **kwargs)


async def run_tabix(args: list[str], **kwargs) -> tuple[int, str, str]:
    """Run tabix indexing."""
    return await run_wsl_command("tabix", args, **kwargs)


# Test function
async def test_wsl_tools():
    """Test that all WSL tools are working."""
    print("Testing WSL bioinformatics tools...")

    if not is_wsl_available():
        print("[FAIL] WSL is not available")
        return False

    print("[OK] WSL is available")

    tools = get_available_tools()
    all_ok = True

    for tool, available in tools.items():
        status = "[OK]" if available else "[MISSING]"
        print(f"  {status} {tool}")
        if tool in ("bwa-mem2", "samtools", "bcftools") and not available:
            all_ok = False

    # Test actual execution
    print("\nTesting execution...")

    returncode, stdout, stderr = await run_samtools(["--version"])
    if returncode == 0 and "samtools" in stdout:
        print(f"  [OK] samtools: {stdout.split()[1]}")
    else:
        print(f"  [FAIL] samtools: {stderr}")
        all_ok = False

    return all_ok


if __name__ == "__main__":
    import asyncio

    asyncio.run(test_wsl_tools())
