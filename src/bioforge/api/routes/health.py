"""
Health Check Routes.

Provides comprehensive health check endpoints for monitoring:
- /health - Basic health status
- /health/ready - Readiness probe (all dependencies)
- /health/live - Liveness probe (minimal)
"""

import os
import shutil
import time
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from bioforge.config import settings
from bioforge.api.deps import get_session

router = APIRouter(tags=["health"])

# Track startup time
_startup_time = datetime.utcnow()


def _get_disk_usage(path: str = "/") -> dict[str, Any]:
    """Get disk usage statistics."""
    try:
        # On Windows, use current drive
        if os.name == 'nt':
            path = os.path.splitdrive(os.getcwd())[0] + "\\"
        
        usage = shutil.disk_usage(path)
        return {
            "total_gb": round(usage.total / (1024**3), 2),
            "used_gb": round(usage.used / (1024**3), 2),
            "free_gb": round(usage.free / (1024**3), 2),
            "percent_used": round((usage.used / usage.total) * 100, 1),
        }
    except Exception as e:
        return {"error": str(e)}


def _check_rust_core() -> dict[str, Any]:
    """Check if bioforge_core Rust library is available."""
    try:
        import bioforge_core
        return {
            "available": True,
            "version": bioforge_core.__version__,
        }
    except ImportError:
        return {
            "available": False,
            "version": None,
        }


async def _check_database(session: AsyncSession) -> dict[str, Any]:
    """Check database connectivity."""
    start = time.time()
    try:
        result = await session.execute(text("SELECT 1"))
        _ = result.scalar()
        latency_ms = round((time.time() - start) * 1000, 2)
        return {
            "status": "healthy",
            "latency_ms": latency_ms,
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e),
        }


async def _check_redis() -> dict[str, Any]:
    """Check Redis connectivity."""
    start = time.time()
    try:
        from bioforge.api.deps import get_arq_pool
        pool = await get_arq_pool()
        if pool:
            info = await pool.info()
            latency_ms = round((time.time() - start) * 1000, 2)
            return {
                "status": "healthy",
                "latency_ms": latency_ms,
                "connected_clients": info.get("connected_clients"),
                "used_memory_human": info.get("used_memory_human"),
            }
        return {"status": "not_configured"}
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e),
        }


def _check_external_tools() -> dict[str, Any]:
    """Check external bioinformatics tools."""
    tools = {}
    
    # Check for BWA
    bwa_path = shutil.which("bwa") or shutil.which("bwa-mem2")
    tools["bwa"] = {
        "available": bwa_path is not None,
        "path": bwa_path,
    }
    
    # Check for samtools
    samtools_path = shutil.which("samtools")
    tools["samtools"] = {
        "available": samtools_path is not None,
        "path": samtools_path,
    }
    
    # Check for bcftools
    bcftools_path = shutil.which("bcftools")
    tools["bcftools"] = {
        "available": bcftools_path is not None,
        "path": bcftools_path,
    }
    
    # Check for GATK
    gatk_path = shutil.which("gatk")
    tools["gatk"] = {
        "available": gatk_path is not None,
        "path": gatk_path,
    }
    
    return tools


@router.get("/health")
async def health_check():
    """
    Basic health check endpoint.
    
    Returns minimal health status for load balancers.
    """
    return {
        "status": "healthy",
        "app": settings.app_name,
        "version": settings.app_version,
        "environment": settings.env,
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.get("/health/live")
async def liveness_probe():
    """
    Kubernetes liveness probe.
    
    Returns 200 if the application is running.
    """
    return {"status": "alive"}


@router.get("/health/ready")
async def readiness_probe(session: AsyncSession = Depends(get_session)):
    """
    Kubernetes readiness probe.
    
    Checks all dependencies and returns detailed status.
    """
    checks = {}
    overall_healthy = True
    
    # Database check
    db_status = await _check_database(session)
    checks["database"] = db_status
    if db_status.get("status") != "healthy":
        overall_healthy = False
    
    # Redis check
    redis_status = await _check_redis()
    checks["redis"] = redis_status
    # Redis being down is a warning, not a failure
    
    # Rust core check
    checks["rust_core"] = _check_rust_core()
    
    # Disk check
    disk = _get_disk_usage()
    checks["disk"] = disk
    if disk.get("percent_used", 0) > 90:
        overall_healthy = False
        disk["warning"] = "Disk usage above 90%"
    
    # External tools
    checks["tools"] = _check_external_tools()
    
    # Uptime
    uptime_seconds = (datetime.utcnow() - _startup_time).total_seconds()
    
    response = {
        "status": "ready" if overall_healthy else "not_ready",
        "app": settings.app_name,
        "version": settings.app_version,
        "environment": settings.env,
        "uptime_seconds": round(uptime_seconds, 0),
        "timestamp": datetime.utcnow().isoformat(),
        "checks": checks,
    }
    
    if not overall_healthy:
        raise HTTPException(status_code=503, detail=response)
    
    return response


@router.get("/health/detailed")
async def detailed_health(session: AsyncSession = Depends(get_session)):
    """
    Detailed health check with full diagnostics.
    
    For admin/debugging purposes.
    """
    checks = {}
    
    # Database
    checks["database"] = await _check_database(session)
    
    # Redis
    checks["redis"] = await _check_redis()
    
    # Rust core
    checks["rust_core"] = _check_rust_core()
    
    # Disk
    checks["disk"] = _get_disk_usage()
    
    # External tools
    checks["tools"] = _check_external_tools()
    
    # System info
    import platform
    import sys
    
    checks["system"] = {
        "python_version": sys.version,
        "platform": platform.platform(),
        "processor": platform.processor(),
        "cpu_count": os.cpu_count(),
    }
    
    # Memory (if psutil available)
    try:
        import psutil
        mem = psutil.virtual_memory()
        checks["memory"] = {
            "total_gb": round(mem.total / (1024**3), 2),
            "available_gb": round(mem.available / (1024**3), 2),
            "percent_used": mem.percent,
        }
    except ImportError:
        checks["memory"] = {"error": "psutil not installed"}
    
    # Uptime
    uptime_seconds = (datetime.utcnow() - _startup_time).total_seconds()
    
    return {
        "status": "healthy",
        "app": settings.app_name,
        "version": settings.app_version,
        "environment": settings.env,
        "debug": settings.debug,
        "uptime_seconds": round(uptime_seconds, 0),
        "timestamp": datetime.utcnow().isoformat(),
        "checks": checks,
    }


@router.get("/")
async def root():
    """Root endpoint with API info."""
    return {
        "app": settings.app_name,
        "version": settings.app_version,
        "description": "Genomic Analysis Platform",
        "docs": "/docs" if settings.debug else None,
        "health": "/health",
        "api": settings.api_prefix,
    }
