import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from src.main import app

@pytest.mark.asyncio
async def test_run_dynamic_pipeline(test_client, container):
    """Test the pipeline run endpoint with background task execution"""
    # Mock the pipeline execution to prevent actual execution
    mock_run_pipeline = AsyncMock()
    
    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline):
        body = {
            "base_pipeline": "youtube_basic",  # Using youtube_basic from conftest.py
            "url": "https://youtu.be/example",
            "structuredOverview": True,
            "sections": True,
            "qaGeneration": False,
            "contentSummary": True,
            "sectionSummaries": False,
            "overwriteExisting": False,
            "whisperModel": "tiny",
            "languageModel": "gpt-4"
        }
        
        response = await test_client.post("/v1/pipelines/run", json=body)
        assert response.status_code == 200
        
        data = response.json()
        assert "task_id" in data
        assert "status" in data
        assert data["status"] == "created"  # Initial status should be "created"
        
        # Test status endpoint
        task_id = data["task_id"]
        status_response = await test_client.get(f"/v1/pipelines/status/{task_id}")
        assert status_response.status_code == 200
        
        status_data = status_response.json()
        assert status_data["full_id"] == task_id
        assert status_data["pipeline_id"] == "youtube_basic"
        assert status_data["status"] == "created"
        assert status_data["params"] == body
        assert "created_at" in status_data
        assert "error" in status_data
        assert status_data["error"] is None

@pytest.mark.asyncio
async def test_run_dynamic_pipeline_invalid_pipeline(test_client):
    """Test the pipeline run endpoint with an invalid pipeline ID"""
    body = {
        "base_pipeline": "nonexistent_pipeline",
        "url": "https://youtu.be/example",
        "structuredOverview": True,
        "sections": True,
        "qaGeneration": False,
        "contentSummary": True,
        "sectionSummaries": False,
        "overwriteExisting": False,
        "whisperModel": "tiny",
        "languageModel": "gpt-4"
    }
    
    response = await test_client.post("/v1/pipelines/run", json=body)
    assert response.status_code == 404
    data = response.json()
    assert "detail" in data
    assert "not found" in data["detail"].lower()

@pytest.mark.asyncio
async def test_get_pipeline_status_not_found(test_client):
    """Test getting status for a nonexistent task"""
    response = await test_client.get("/v1/pipelines/status/nonexistent")
    assert response.status_code == 404
    data = response.json()
    assert "detail" in data
    assert "not found" in data["detail"].lower()

@pytest.mark.asyncio
async def test_get_pipeline_status_with_short_id(test_client, container):
    """Test getting status using the short task ID (first 8 characters)"""
    # Mock the pipeline execution
    mock_run_pipeline = AsyncMock()
    
    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline):
        # First create a task
        body = {
            "base_pipeline": "youtube_basic",
            "url": "https://youtu.be/example",
            "structuredOverview": True,
            "sections": True,
            "qaGeneration": False,
            "contentSummary": True,
            "sectionSummaries": False,
            "overwriteExisting": False,
            "whisperModel": "tiny",
            "languageModel": "gpt-4"
        }
        
        response = await test_client.post("/v1/pipelines/run", json=body)
        assert response.status_code == 200
        data = response.json()
        task_id = data["task_id"]
        
        # Get status using short ID
        short_id = task_id[:8]
        status_response = await test_client.get(f"/v1/pipelines/status/{short_id}")
        assert status_response.status_code == 200
        
        status_data = status_response.json()
        assert status_data["id"] == short_id
        assert status_data["full_id"] == task_id 