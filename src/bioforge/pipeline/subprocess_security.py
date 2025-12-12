"""
Subprocess Security Module for BioForge.

Provides secure subprocess execution with input validation
to prevent command injection vulnerabilities (S603/S607).
"""

import logging
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any


logger = logging.getLogger(__name__)


# Whitelist of allowed bioinformatics tools
ALLOWED_TOOLS = frozenset(
    {
        # Aligners
        "bwa",
        "bwa-mem2",
        "minimap2",
        "bowtie2",
        "bowtie2-build",
        "STAR",
        "hisat2",
        "hisat2-build",
        # SAM/BAM tools
        "samtools",
        "sambamba",
        "picard",
        # Variant callers
        "gatk",
        "freebayes",
        "bcftools",
        "deepvariant",
        "strelka2",
        "mutect2",
        # QC tools
        "fastqc",
        "fastp",
        "cutadapt",
        "trimmomatic",
        "multiqc",
        "qualimap",
        # Annotation
        "vep",
        "snpeff",
        "annovar",
        # Utilities
        "bgzip",
        "tabix",
        "bedtools",
        "vcftools",
        "java",
        "python",
        "python3",
        "Rscript",
        # WSL
        "wsl",
        "bash",
        "sh",
    }
)

# Characters not allowed in paths/arguments (shell metacharacters)
DANGEROUS_CHARS = re.compile(r'[;&|`$(){}[\]<>!\n\r\\\'"]')

# Valid sample name pattern (alphanumeric, underscore, hyphen, dot)
VALID_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9_.\-]+$")

# Valid file path pattern
VALID_PATH_PATTERN = re.compile(r"^[a-zA-Z0-9_./\-:\\]+$")


class SubprocessSecurityError(Exception):
    """Raised when subprocess security validation fails."""

    pass


def validate_tool(tool: str) -> str:
    """
    Validate that a tool is in the allowed whitelist.

    Args:
        tool: Tool name or path

    Returns:
        Validated tool name

    Raises:
        SubprocessSecurityError: If tool is not allowed
    """
    # Extract base name if full path provided
    tool_name = Path(tool).name

    if tool_name not in ALLOWED_TOOLS:
        raise SubprocessSecurityError(
            f"Tool '{tool_name}' is not in the allowed tools whitelist. "
            f"Allowed tools: {', '.join(sorted(ALLOWED_TOOLS))}"
        )

    # Verify tool exists
    tool_path = shutil.which(tool_name) or shutil.which(tool)
    if tool_path is None:
        logger.warning(f"Tool '{tool_name}' not found in PATH")

    return tool_name


def validate_path(path: str | Path, must_exist: bool = False) -> Path:
    """
    Validate a file path for shell safety.

    Args:
        path: File path to validate
        must_exist: If True, verify path exists

    Returns:
        Validated Path object

    Raises:
        SubprocessSecurityError: If path contains dangerous characters
    """
    path_str = str(path)

    # Check for dangerous characters
    if DANGEROUS_CHARS.search(path_str):
        dangerous_found = DANGEROUS_CHARS.findall(path_str)
        raise SubprocessSecurityError(
            f"Path contains dangerous characters: {dangerous_found}. Path: {path_str}"
        )

    # Check path pattern
    if not VALID_PATH_PATTERN.match(path_str):
        raise SubprocessSecurityError(f"Path contains invalid characters: {path_str}")

    path_obj = Path(path_str)

    # Check for path traversal attempts
    try:
        path_obj.resolve()
        # Ensure no .. tricks
        if ".." in path_obj.parts:
            logger.warning(f"Path contains '..': {path_str}")
    except Exception as e:
        raise SubprocessSecurityError(f"Invalid path: {path_str}") from e

    if must_exist and not path_obj.exists():
        raise SubprocessSecurityError(f"Path does not exist: {path_str}")

    return path_obj


def validate_sample_name(name: str) -> str:
    """
    Validate a sample name for shell safety.

    Args:
        name: Sample name to validate

    Returns:
        Validated sample name

    Raises:
        SubprocessSecurityError: If name contains invalid characters
    """
    if not name:
        raise SubprocessSecurityError("Sample name cannot be empty")

    if len(name) > 256:
        raise SubprocessSecurityError(f"Sample name too long: {len(name)} chars (max 256)")

    if not VALID_NAME_PATTERN.match(name):
        raise SubprocessSecurityError(
            f"Sample name contains invalid characters: {name}. "
            f"Only alphanumeric, underscore, hyphen, and dot allowed."
        )

    return name


def validate_argument(arg: str, arg_name: str = "argument") -> str:
    """
    Validate a command argument for shell safety.

    Args:
        arg: Argument value to validate
        arg_name: Name of argument for error messages

    Returns:
        Validated argument

    Raises:
        SubprocessSecurityError: If argument contains dangerous characters
    """
    if DANGEROUS_CHARS.search(arg):
        dangerous_found = DANGEROUS_CHARS.findall(arg)
        raise SubprocessSecurityError(
            f"{arg_name} contains dangerous characters: {dangerous_found}. Value: {arg}"
        )

    return arg


def validate_command(cmd: list[str]) -> list[str]:
    """
    Validate a complete command for subprocess execution.

    Args:
        cmd: Command as list of strings

    Returns:
        Validated command

    Raises:
        SubprocessSecurityError: If any part of command is invalid
    """
    if not cmd:
        raise SubprocessSecurityError("Command cannot be empty")

    # Validate tool (first element)
    validated_cmd = [validate_tool(cmd[0])]

    # Validate remaining arguments
    for i, arg in enumerate(cmd[1:], 1):
        # Skip validation for flags
        if arg.startswith("-"):
            validated_cmd.append(arg)
            continue

        # Check for dangerous characters
        if DANGEROUS_CHARS.search(arg):
            # Could be a path or value - validate accordingly
            try:
                validate_path(arg)
            except SubprocessSecurityError:
                validate_argument(arg, f"argument[{i}]")

        validated_cmd.append(arg)

    return validated_cmd


def run_secure(
    cmd: list[str],
    check: bool = True,
    capture_output: bool = True,
    text: bool = True,
    timeout: int | None = None,
    cwd: str | Path | None = None,
    env: dict[str, str] | None = None,
    **kwargs: Any,
) -> subprocess.CompletedProcess:
    """
    Securely run a subprocess command with validation.

    This is a secure wrapper around subprocess.run that:
    1. Validates the command tool is whitelisted
    2. Checks arguments for shell injection characters
    3. Never uses shell=True
    4. Logs execution for audit

    Args:
        cmd: Command as list of strings
        check: Raise exception on non-zero exit
        capture_output: Capture stdout/stderr
        text: Return text instead of bytes
        timeout: Timeout in seconds
        cwd: Working directory
        env: Environment variables
        **kwargs: Additional subprocess.run arguments

    Returns:
        CompletedProcess instance

    Raises:
        SubprocessSecurityError: If validation fails
        subprocess.CalledProcessError: If check=True and command fails
        subprocess.TimeoutExpired: If timeout exceeded
    """
    # Validate command
    validated_cmd = validate_command(cmd)

    # Validate working directory if provided
    if cwd is not None:
        cwd = str(validate_path(cwd, must_exist=True))

    # Log command execution (without sensitive data)
    logger.debug(f"Executing: {validated_cmd[0]} with {len(validated_cmd) - 1} args")

    # Never use shell=True
    if kwargs.get("shell"):
        raise SubprocessSecurityError("shell=True is not allowed for security")
    kwargs["shell"] = False

    try:
        result = subprocess.run(
            validated_cmd,
            check=check,
            capture_output=capture_output,
            text=text,
            timeout=timeout,
            cwd=cwd,
            env=env,
            **kwargs,
        )

        logger.debug(f"Command completed with return code: {result.returncode}")
        return result

    except subprocess.CalledProcessError as e:
        logger.error(f"Command failed: {validated_cmd[0]}, exit code: {e.returncode}")
        raise
    except subprocess.TimeoutExpired:
        logger.error(f"Command timed out: {validated_cmd[0]}")
        raise


def run_secure_pipeline(
    commands: list[list[str]], timeout: int | None = None
) -> tuple[bool, str, str]:
    """
    Run a pipeline of commands, stopping on first failure.

    Args:
        commands: List of commands to run in sequence
        timeout: Timeout per command

    Returns:
        Tuple of (success, stdout, stderr)
    """
    all_stdout = []
    all_stderr = []

    for cmd in commands:
        try:
            result = run_secure(cmd, timeout=timeout)
            all_stdout.append(result.stdout or "")
            all_stderr.append(result.stderr or "")
        except (SubprocessSecurityError, subprocess.CalledProcessError) as e:
            all_stderr.append(str(e))
            return False, "\n".join(all_stdout), "\n".join(all_stderr)

    return True, "\n".join(all_stdout), "\n".join(all_stderr)


# Convenience aliases
secure_run = run_secure
validate = validate_command
