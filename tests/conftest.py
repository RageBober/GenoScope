"""
Pytest configuration and fixtures for BioForge tests.
"""

import asyncio
import os
import sys
from pathlib import Path
from typing import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

# Setup paths
PROJECT_ROOT = Path(__file__).parent.parent
SRC_DIR = PROJECT_ROOT / "src"
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(SRC_DIR))

# Test environment
os.environ["TESTING"] = "true"
os.environ["ENV"] = "testing"
os.environ["DEBUG"] = "true"
os.environ["DB_URL"] = "sqlite+aiosqlite:///./test_bioforge.db"
os.environ["DB_ECHO"] = "false"


# ─────────────────────────────────────────────────────────────────────────────
# Pytest Configuration
# ─────────────────────────────────────────────────────────────────────────────

def pytest_configure(config):
    """Configure pytest markers."""
    config.addinivalue_line("markers", "unit: Unit tests")
    config.addinivalue_line("markers", "integration: Integration tests")
    config.addinivalue_line("markers", "slow: Slow tests")
    config.addinivalue_line("markers", "e2e: End-to-end tests")


def pytest_addoption(parser):
    """Add custom CLI options."""
    parser.addoption("--unit-only", action="store_true", help="Run only unit tests")
    parser.addoption("--include-slow", action="store_true", help="Include slow tests")


def pytest_collection_modifyitems(config, items):
    """Modify test collection based on markers."""
    if config.getoption("--unit-only"):
        skip = pytest.mark.skip(reason="--unit-only specified")
        for item in items:
            if "integration" in item.keywords or "e2e" in item.keywords:
                item.add_marker(skip)
    
    if not config.getoption("--include-slow"):
        skip = pytest.mark.skip(reason="use --include-slow to run")
        for item in items:
            if "slow" in item.keywords:
                item.add_marker(skip)


# ─────────────────────────────────────────────────────────────────────────────
# Database Fixtures
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session")
async def test_engine():
    """Create test database engine."""
    from bioforge.db import Base
    
    engine = create_async_engine(
        "sqlite+aiosqlite:///./test_bioforge.db",
        echo=False,
    )
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    yield engine
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    
    await engine.dispose()
    
    # Cleanup test database file
    db_path = Path("./test_bioforge.db")
    if db_path.exists():
        db_path.unlink()


@pytest_asyncio.fixture
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """Create database session for each test."""
    session_factory = async_sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    
    async with session_factory() as session:
        yield session
        await session.rollback()


# ─────────────────────────────────────────────────────────────────────────────
# App & Client Fixtures
# ─────────────────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def app(test_engine, db_session):
    """Create test FastAPI application."""
    from bioforge.api.app import create_app
    from bioforge.api.deps import get_session
    
    test_app = create_app()
    
    async def override_get_session():
        yield db_session
    
    test_app.dependency_overrides[get_session] = override_get_session
    
    yield test_app


@pytest_asyncio.fixture
async def client(app) -> AsyncGenerator[AsyncClient, None]:
    """Create async HTTP test client."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as ac:
        yield ac


# ─────────────────────────────────────────────────────────────────────────────
# User & Auth Fixtures
# ─────────────────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def test_user(client) -> dict:
    """Create a test user."""
    user_data = {
        "email": "testuser@bioforge.dev",
        "password": "testpassword123",
        "full_name": "Test User"
    }
    
    response = await client.post("/api/v1/auth/register", json=user_data)
    
    if response.status_code == 400:  # Already exists
        pass
    
    return user_data


@pytest_asyncio.fixture
async def auth_headers(client, test_user) -> dict:
    """Get auth headers for authenticated requests."""
    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": test_user["email"],
            "password": test_user["password"],
        }
    )
    
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# ─────────────────────────────────────────────────────────────────────────────
# Data Fixtures
# ─────────────────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def test_project(client, auth_headers) -> dict:
    """Create a test project."""
    response = await client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={
            "name": "Test Project",
            "description": "A test project",
            "reference_genome": "GRCh38"
        }
    )
    return response.json()


@pytest_asyncio.fixture
async def test_sample(client, auth_headers, test_project) -> dict:
    """Create a test sample."""
    response = await client.post(
        "/api/v1/samples",
        headers=auth_headers,
        json={
            "name": "Test Sample",
            "project_id": test_project["id"],
            "organism": "Homo sapiens",
            "sample_type": "blood"
        }
    )
    return response.json()


@pytest_asyncio.fixture
async def test_job(client, auth_headers, test_sample) -> dict:
    """Create a test job."""
    response = await client.post(
        "/api/v1/jobs",
        headers=auth_headers,
        json={
            "sample_id": test_sample["id"],
            "job_type": "qc"
        }
    )
    return response.json()


@pytest_asyncio.fixture
async def test_variant(db_session, test_sample) -> dict:
    """Create a test variant."""
    from bioforge.models import Variant
    
    variant = Variant(
        chromosome="chr1",
        position=12345,
        ref="A",
        alt="G",
        sample_id=test_sample["id"],
        variant_type="SNV",
        quality=30.0,
        filter_status="PASS"
    )
    db_session.add(variant)
    await db_session.commit()
    await db_session.refresh(variant)
    
    return {"id": variant.id, "chromosome": variant.chromosome}


# ─────────────────────────────────────────────────────────────────────────────
# Utility Fixtures
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def project_root() -> Path:
    """Project root directory."""
    return PROJECT_ROOT


@pytest.fixture(scope="session")
def test_data_dir(project_root) -> Path:
    """Test data directory."""
    path = project_root / "tests" / "data"
    path.mkdir(exist_ok=True, parents=True)
    return path


@pytest.fixture
def sample_fastq_content() -> str:
    """Sample FASTQ content."""
    return """@SEQ1
ATCGATCGATCGATCGATCGATCGATCGATCG
+
IIIIIIIIIIIIIIIIIIIIIIIIIIIIIIII
@SEQ2
GCTAGCTAGCTAGCTAGCTAGCTAGCTAGCTA
+
HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH
"""


@pytest.fixture
def sample_vcf_content() -> str:
    """Sample VCF content."""
    return """##fileformat=VCFv4.2
##contig=<ID=chr1,length=249250621>
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tSAMPLE1
chr1\t100\trs123\tA\tG\t30\tPASS\tDP=20\tGT:GQ\t0/1:99
chr1\t200\t.\tC\tT\t40\tPASS\tDP=25\tGT:GQ\t1/1:99
"""
