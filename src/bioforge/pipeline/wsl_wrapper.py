"""WSL wrapper for bioinformatics tools.

This module provides functions to run bioinformatics tools (bwa-mem2, samtools, etc.)
through WSL on Windows, or natively on Linux/macOS.
"""

import asyncio
import logging
import os
import platform
import shlex
import shutil
from pathlib import Path

from bioforge.pipeline.subprocess_security import (
    ALLOWED_TOOLS,
    SubprocessSecurityError,
)


logger = logging.getLogger("bioforge.wsl")

# Detect if running on Windows
IS_WINDOWS = platform.system() == "Windows"

# WSL distribution to use
WSL_DISTRO = os.environ.get("BIOFORGE_WSL_DISTRO", "Ubuntu")

# Conda environment activation command
CONDA_ACTIVATE = "source ~/miniforge3/etc/profile.d/conda.sh && conda activate base"

# WSL-specific allowed tools
WSL_ALLOWED_TOOLS = ALLOWED_TOOLS | frozenset(
    {
        "which",
        "conda",
        "source",
    }
)


def validate_wsl_tool(tool: str) -> str:
    """Validate that a tool is allowed for execution.

    Args:
        tool: Tool name to validate

    Returns:
        Validated tool name

    Raises:
        SubprocessSecurityError: If tool is not allowed
    """
    tool_name = Path(tool).name
    if tool_name not in WSL_ALLOWED_TOOLS:
        raise SubprocessSecurityError(
            f"Tool '{tool_name}' is not allowed. Allowed: {', '.join(sorted(WSL_ALLOWED_TOOLS))}"
        )
    return tool_name


def windows_to_wsl_path(windows_path: str | Path) -> str:
    """Convert Windows path to WSL path.

    Examples:
        C:\\Users\\John\\file.txt -> /mnt/c/Users/John/file.txt
        D:\\data\\sample.fastq -> /mnt/d/data/sample.fastq
    """
    if not IS_WINDOWS:
        return str(windows_path)

    path = Path(windows_path)

    # Handle absolute paths with drive letters
    if path.is_absolute() and len(path.parts) > 0:
        drive = path.parts[0]  # e.g., "C:\\"
        if len(drive) >= 2 and drive[1] == ":":
            drive_letter = drive[0].lower()
            rest = "/".join(path.parts[1:])
            return f"/mnt/{drive_letter}/{rest}"

    return str(windows_path).replace("\\", "/")


def wsl_to_windows_path(wsl_path: str) -> str:
    """Convert WSL path to Windows path.

    Examples:
        /mnt/c/Users/John/file.txt -> C:\\Users\\John\\file.txt
    """
    if not IS_WINDOWS:
        return wsl_path

    if wsl_path.startswith("/mnt/") and len(wsl_path) > 6:
        drive_letter = wsl_path[5].upper()
        rest = wsl_path[7:].replace("/", "\\")
        return f"{drive_letter}:\\{rest}"

    return wsl_path


def check_tool(tool: str) -> bool:
    """Check if a bioinformatics tool is available.

    On Windows, checks in WSL. On Linux/macOS, checks in PATH.
    """
    if IS_WINDOWS:
        return check_tool_wsl(tool)
    else:
        return shutil.which(tool) is not None


def check_tool_wsl(tool: str) -> bool:
    """Check if a tool is available in WSL."""
    import subprocess

    try:
        # Validate tool for security (S603)
        validated_tool = validate_wsl_tool(tool)
        cmd = f"{CONDA_ACTIVATE} && which {validated_tool}"
        result = subprocess.run(
            ["wsl", "-d", WSL_DISTRO, "--", "bash", "-c", cmd],
            capture_output=True,
            timeout=10,
        )
        return result.returncode == 0
    except SubprocessSecurityError:
        return False
    except Exception as e:
        logger.warning(f"Failed to check tool {tool} in WSL: {e}")
        return False


def get_tool_path(tool: str) -> str | None:
    """Get path to a bioinformatics tool.

    Returns WSL path on Windows, native path on Linux/macOS.
    """
    if IS_WINDOWS:
        if check_tool_wsl(tool):
            return tool  # Use tool name directly, will run via WSL
        return None
    else:
        return shutil.which(tool)


async def run_tool(
    tool: str,
    args: list[str],
    cwd: Path | str | None = None,
    timeout: int = 3600,
    input_data: bytes | None = None,
) -> tuple[int, str, str]:
    """Run a bioinformatics tool.

    On Windows, runs via WSL. On Linux/macOS, runs natively.

    Args:
        tool: Tool name (e.g., 'bwa-mem2', 'samtools')
        args: Command arguments
        cwd: Working directory
        timeout: Timeout in seconds
        input_data: Optional stdin input

    Raises:
        SubprocessSecurityError: If tool is not in the allowed list

    Returns:
        Tuple of (return_code, stdout, stderr)
    """
    # Validate tool for security (S603/S607)
    validate_wsl_tool(tool)

    if IS_WINDOWS:
        return await run_tool_wsl(tool, args, cwd, timeout, input_data)
    else:
        return await run_tool_native(tool, args, cwd, timeout, input_data)


async def run_tool_native(
    tool: str,
    args: list[str],
    cwd: Path | str | None = None,
    timeout: int = 3600,
    input_data: bytes | None = None,
) -> tuple[int, str, str]:
    """Run tool natively (Linux/macOS)."""
    cmd = [tool, *args]
    logger.info(f"Running native: {' '.join(cmd)}")

    process = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=cwd,
        stdin=asyncio.subprocess.PIPE if input_data else None,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )

    try:
        stdout, stderr = await asyncio.wait_for(
            process.communicate(input_data),
            timeout=timeout,
        )
        return (
            process.returncode or 0,
            stdout.decode() if stdout else "",
            stderr.decode() if stderr else "",
        )
    except TimeoutError as err:
        process.kill()
        raise TimeoutError(f"Command timed out after {timeout}s") from err


async def run_tool_wsl(
    tool: str,
    args: list[str],
    cwd: Path | str | None = None,
    timeout: int = 3600,
    input_data: bytes | None = None,
) -> tuple[int, str, str]:
    """Run tool via WSL (Windows)."""
    # Convert paths in arguments
    converted_args = []
    for arg in args:
        # Check if argument looks like a Windows path
        if isinstance(arg, str) and (
            (len(arg) > 2 and arg[1] == ":")  # C:\...
            or arg.startswith("\\\\")  # UNC path
            or "\\" in arg  # Contains backslash
        ):
            converted_args.append(windows_to_wsl_path(arg))
        else:
            converted_args.append(str(arg))

    # Build the command - use shlex.quote for proper shell escaping (S603)
    quoted_args = " ".join(shlex.quote(arg) for arg in converted_args)
    tool_cmd = f"{tool} {quoted_args}"
    full_cmd = f"{CONDA_ACTIVATE} && {tool_cmd}"

    # Convert working directory
    wsl_cwd = None
    if cwd:
        wsl_cwd = windows_to_wsl_path(cwd)
        full_cmd = f"cd {shlex.quote(wsl_cwd)} && {full_cmd}"

    logger.info(f"Running WSL: {tool_cmd}")

    process = await asyncio.create_subprocess_exec(
        "wsl",
        "-d",
        WSL_DISTRO,
        "--",
        "bash",
        "-c",
        full_cmd,
        stdin=asyncio.subprocess.PIPE if input_data else None,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )

    try:
        stdout, stderr = await asyncio.wait_for(
            process.communicate(input_data),
            timeout=timeout,
        )
        return (
            process.returncode or 0,
            stdout.decode() if stdout else "",
            stderr.decode() if stderr else "",
        )
    except TimeoutError as err:
        process.kill()
        raise TimeoutError(f"Command timed out after {timeout}s") from err


async def run_pipeline_command(
    cmd: list[str],
    cwd: Path | str | None = None,
    timeout: int = 3600,
) -> tuple[int, str, str]:
    """Run a pipeline command (convenience wrapper).

    The first element of cmd is the tool name, rest are arguments.
    """
    if not cmd:
        raise ValueError("Empty command")

    tool = cmd[0]
    args = cmd[1:]

    return await run_tool(tool, args, cwd, timeout)


# Tool-specific helpers


async def run_bwa_mem2(
    reference: Path,
    fastq_r1: Path,
    fastq_r2: Path | None = None,
    threads: int = 4,
    read_group: str | None = None,
    timeout: int = 7200,
) -> tuple[int, str, str]:
    """Run BWA-MEM2 alignment."""
    args = ["mem", "-t", str(threads)]

    if read_group:
        args.extend(["-R", read_group])

    args.append(str(reference))
    args.append(str(fastq_r1))

    if fastq_r2:
        args.append(str(fastq_r2))

    return await run_tool("bwa-mem2", args, timeout=timeout)


async def run_samtools_sort(
    input_sam: Path,
    output_bam: Path,
    threads: int = 4,
    timeout: int = 3600,
) -> tuple[int, str, str]:
    """Run samtools sort."""
    args = ["sort", "-@", str(threads), "-o", str(output_bam), str(input_sam)]
    return await run_tool("samtools", args, timeout=timeout)


async def run_samtools_index(
    bam_file: Path,
    timeout: int = 1800,
) -> tuple[int, str, str]:
    """Run samtools index."""
    args = ["index", str(bam_file)]
    return await run_tool("samtools", args, timeout=timeout)


async def run_bcftools_mpileup(
    reference: Path,
    bam_file: Path,
    timeout: int = 7200,
) -> tuple[int, str, str]:
    """Run bcftools mpileup."""
    args = ["mpileup", "-f", str(reference), "-Ou", str(bam_file)]
    return await run_tool("bcftools", args, timeout=timeout)


async def run_bcftools_call(
    input_data: bytes,
    output_vcf: Path,
    timeout: int = 3600,
) -> tuple[int, str, str]:
    """Run bcftools call on piped input."""
    args = ["call", "-mv", "-Ov", "-o", str(output_vcf)]
    return await run_tool("bcftools", args, timeout=timeout, input_data=input_data)


async def run_fastp(
    fastq_r1: Path,
    fastq_r2: Path | None = None,
    html_report: Path | None = None,
    json_report: Path | None = None,
    threads: int = 4,
    timeout: int = 1800,
) -> tuple[int, str, str]:
    """Run fastp QC."""
    args = ["-i", str(fastq_r1)]

    if fastq_r2:
        args.extend(["-I", str(fastq_r2)])

    if html_report:
        args.extend(["-h", str(html_report)])

    if json_report:
        args.extend(["-j", str(json_report)])

    args.extend(["--thread", str(threads)])

    return await run_tool("fastp", args, timeout=timeout)


# Verification function


async def verify_tools() -> dict[str, bool]:
    """Verify all required bioinformatics tools are available."""
    tools = ["bwa-mem2", "samtools", "bcftools", "fastp", "tabix"]
    results = {}

    for tool in tools:
        results[tool] = check_tool(tool)
        status = "✓" if results[tool] else "✗"
        logger.info(f"Tool {tool}: {status}")

    return results


if __name__ == "__main__":
    # Test the wrapper
    import asyncio

    async def test():
        print(f"Platform: {platform.system()}")
        print(f"IS_WINDOWS: {IS_WINDOWS}")
        print()

        # Test path conversion
        if IS_WINDOWS:
            test_path = r"C:\Users\Test\data\sample.fastq"
            wsl_path = windows_to_wsl_path(test_path)
            print(f"Windows path: {test_path}")
            print(f"WSL path: {wsl_path}")
            print()

        # Verify tools
        print("Checking tools...")
        results = await verify_tools()

        all_ok = all(results.values())
        print(f"\nAll tools available: {all_ok}")

        return all_ok

    asyncio.run(test())
