"""
BioForge API Tests - Comprehensive test suite
"""

import pytest
from pathlib import Path
from unittest.mock import patch, AsyncMock
import tempfile
import os

# Test configuration
os.environ["TESTING"] = "true"
os.environ["DB_URL"] = "sqlite+aiosqlite:///./test_bioforge.db"
os.environ["REDIS_URL"] = "redis://localhost:6379/15"


class TestHealthEndpoints:
    """Tests for health check endpoints."""
    
    @pytest.mark.asyncio
    async def test_health_check(self, client):
        """Test basic health check."""
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data
        assert "app" in data
    
    @pytest.mark.asyncio
    async def test_root_endpoint(self, client):
        """Test root endpoint."""
        response = await client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "app" in data
        assert data["docs"] == "/docs"


class TestAuthEndpoints:
    """Tests for authentication endpoints."""
    
    @pytest.mark.asyncio
    async def test_register_user(self, client):
        """Test user registration."""
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "test@example.com",
                "password": "securepassword123",
                "full_name": "Test User"
            }
        )
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == "test@example.com"
        assert data["full_name"] == "Test User"
        assert "id" in data
        assert data["is_active"] is True
    
    @pytest.mark.asyncio
    async def test_register_duplicate_email(self, client):
        """Test registration with duplicate email."""
        # First registration
        await client.post(
            "/api/v1/auth/register",
            json={
                "email": "duplicate@example.com",
                "password": "password123",
            }
        )
        # Second registration with same email
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "duplicate@example.com",
                "password": "password456",
            }
        )
        assert response.status_code == 400
        assert "already registered" in response.json()["detail"].lower()
    
    @pytest.mark.asyncio
    async def test_login_success(self, client, test_user):
        """Test successful login."""
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": test_user["email"],
                "password": test_user["password"],
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
    
    @pytest.mark.asyncio
    async def test_login_wrong_password(self, client, test_user):
        """Test login with wrong password."""
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": test_user["email"],
                "password": "wrongpassword",
            }
        )
        assert response.status_code == 401
    
    @pytest.mark.asyncio
    async def test_get_me(self, client, auth_headers):
        """Test get current user."""
        response = await client.get(
            "/api/v1/auth/me",
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert "email" in data
        assert "id" in data
    
    @pytest.mark.asyncio
    async def test_get_me_unauthorized(self, client):
        """Test get me without auth."""
        response = await client.get("/api/v1/auth/me")
        assert response.status_code == 401


class TestProjectEndpoints:
    """Tests for project management endpoints."""
    
    @pytest.mark.asyncio
    async def test_create_project(self, client, auth_headers):
        """Test project creation."""
        response = await client.post(
            "/api/v1/projects",
            headers=auth_headers,
            json={
                "name": "Test Project",
                "description": "A test genomics project",
                "reference_genome": "GRCh38"
            }
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Test Project"
        assert "id" in data
    
    @pytest.mark.asyncio
    async def test_list_projects(self, client, auth_headers, test_project):
        """Test listing projects."""
        response = await client.get(
            "/api/v1/projects",
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 1
    
    @pytest.mark.asyncio
    async def test_get_project(self, client, auth_headers, test_project):
        """Test getting single project."""
        response = await client.get(
            f"/api/v1/projects/{test_project['id']}",
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == test_project["id"]
    
    @pytest.mark.asyncio
    async def test_get_project_not_found(self, client, auth_headers):
        """Test getting non-existent project."""
        response = await client.get(
            "/api/v1/projects/99999",
            headers=auth_headers
        )
        assert response.status_code == 404


class TestSampleEndpoints:
    """Tests for sample management endpoints."""
    
    @pytest.mark.asyncio
    async def test_create_sample(self, client, auth_headers, test_project):
        """Test sample creation."""
        response = await client.post(
            "/api/v1/samples",
            headers=auth_headers,
            json={
                "name": "Sample001",
                "project_id": test_project["id"],
                "organism": "Homo sapiens",
                "sample_type": "blood"
            }
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Sample001"
        assert data["project_id"] == test_project["id"]
    
    @pytest.mark.asyncio
    async def test_list_samples(self, client, auth_headers, test_sample):
        """Test listing samples."""
        response = await client.get(
            "/api/v1/samples",
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
    
    @pytest.mark.asyncio
    async def test_list_samples_by_project(self, client, auth_headers, test_sample, test_project):
        """Test listing samples filtered by project."""
        response = await client.get(
            f"/api/v1/samples?project_id={test_project['id']}",
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        for sample in data:
            assert sample["project_id"] == test_project["id"]


class TestJobEndpoints:
    """Tests for job/pipeline endpoints."""
    
    @pytest.mark.asyncio
    async def test_create_job(self, client, auth_headers, test_sample):
        """Test job creation."""
        response = await client.post(
            "/api/v1/jobs",
            headers=auth_headers,
            json={
                "sample_id": test_sample["id"],
                "job_type": "qc"
            }
        )
        assert response.status_code == 201
        data = response.json()
        assert data["sample_id"] == test_sample["id"]
        assert data["job_type"] == "qc"
        assert data["status"] in ["pending", "queued"]
    
    @pytest.mark.asyncio
    async def test_list_jobs(self, client, auth_headers, test_job):
        """Test listing jobs."""
        response = await client.get(
            "/api/v1/jobs",
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
    
    @pytest.mark.asyncio
    async def test_get_job(self, client, auth_headers, test_job):
        """Test getting single job."""
        response = await client.get(
            f"/api/v1/jobs/{test_job['id']}",
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == test_job["id"]
    
    @pytest.mark.asyncio
    async def test_create_job_invalid_type(self, client, auth_headers, test_sample):
        """Test job creation with invalid type."""
        response = await client.post(
            "/api/v1/jobs",
            headers=auth_headers,
            json={
                "sample_id": test_sample["id"],
                "job_type": "invalid_type"
            }
        )
        assert response.status_code == 400


class TestVariantEndpoints:
    """Tests for variant endpoints."""
    
    @pytest.mark.asyncio
    async def test_list_variants(self, client, auth_headers, test_sample):
        """Test listing variants."""
        response = await client.get(
            f"/api/v1/variants?sample_id={test_sample['id']}",
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
    
    @pytest.mark.asyncio
    async def test_get_variant(self, client, auth_headers, test_variant):
        """Test getting single variant."""
        response = await client.get(
            f"/api/v1/variants/{test_variant['id']}",
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == test_variant["id"]


# Integration tests
class TestPipelineIntegration:
    """Integration tests for full pipeline."""
    
    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_full_workflow(self, client, auth_headers, test_project):
        """Test complete workflow: create sample -> upload -> run job."""
        # Create sample
        sample_resp = await client.post(
            "/api/v1/samples",
            headers=auth_headers,
            json={
                "name": "Integration Test Sample",
                "project_id": test_project["id"],
                "organism": "Homo sapiens"
            }
        )
        assert sample_resp.status_code == 201
        sample = sample_resp.json()
        
        # Create job
        job_resp = await client.post(
            "/api/v1/jobs",
            headers=auth_headers,
            json={
                "sample_id": sample["id"],
                "job_type": "qc"
            }
        )
        assert job_resp.status_code == 201
        job = job_resp.json()
        
        # Check job status
        status_resp = await client.get(
            f"/api/v1/jobs/{job['id']}",
            headers=auth_headers
        )
        assert status_resp.status_code == 200
