import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient
from src.main import app
from pathlib import Path
import json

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

@pytest.mark.asyncio
async def test_get_pipeline_results_success(test_client, container, tmp_path):
    """Test getting results from a completed pipeline run."""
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
        
        # Create task
        response = await test_client.post("/v1/pipelines/run", json=body)
        assert response.status_code == 200
        data = response.json()
        task_id = data["task_id"]
        
        # Create mock artifacts
        task_dir = container.get_task_manager().get_task_dir(task_id)
        json_dir = task_dir / "json"
        text_dir = task_dir / "text"
        json_dir.mkdir(parents=True)
        text_dir.mkdir(parents=True)
        
        # Create some test files
        (json_dir / "summary.json").write_text('{"summary": "Test summary"}')
        (json_dir / "qa_pairs.json").write_text('{"qa": []}')
        (text_dir / "transcript.txt").write_text("Test transcript")
        (task_dir / "metadata.json").write_text('{"status": "completed"}')
        
        # Update task status to completed
        task_manager = container.get_task_manager()
        task_manager.update_task_status(task_id, "completed")
        
        # Get results
        results_response = await test_client.get(f"/v1/pipelines/results/{task_id}")
        assert results_response.status_code == 200
        
        results_data = results_response.json()
        assert results_data["task_id"] == task_id
        assert results_data["pipeline_id"] == "youtube_basic"
        assert results_data["status"] == "completed"
        
        # Verify artifacts
        artifacts = results_data["artifacts"]
        assert "summary" in artifacts
        assert artifacts["summary"]["path"] == "json/summary.json"
        assert artifacts["summary"]["type"] == "json"
        assert artifacts["summary"]["size"] > 0
        
        assert "qa_pairs" in artifacts
        assert artifacts["qa_pairs"]["path"] == "json/qa_pairs.json"
        assert artifacts["qa_pairs"]["type"] == "json"
        
        assert "transcript" in artifacts
        assert artifacts["transcript"]["path"] == "text/transcript.txt"
        assert artifacts["transcript"]["type"] == "text"
        
        assert "metadata" in artifacts
        assert artifacts["metadata"]["path"] == "metadata.json"
        assert artifacts["metadata"]["type"] == "json"

@pytest.mark.asyncio
async def test_get_pipeline_results_not_found(test_client):
    """Test getting results for a nonexistent task."""
    response = await test_client.get("/v1/pipelines/results/nonexistent")
    assert response.status_code == 404
    data = response.json()
    assert "detail" in data
    assert "not found" in data["detail"].lower()

@pytest.mark.asyncio
async def test_get_pipeline_results_not_completed(test_client, container):
    """Test getting results for a task that hasn't completed."""
    # Mock the pipeline execution
    mock_run_pipeline = AsyncMock()
    
    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline):
        # Create task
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
        
        # Try to get results while task is still in "created" state
        results_response = await test_client.get(f"/v1/pipelines/results/{task_id}")
        assert results_response.status_code == 400
        results_data = results_response.json()
        assert "detail" in results_data
        assert "not available" in results_data["detail"].lower()

@pytest.mark.asyncio
async def test_get_pipeline_results_missing_directory(test_client, container):
    """Test handling of missing task directory."""
    # Mock the pipeline execution
    mock_run_pipeline = AsyncMock()
    
    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline):
        # Create task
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
        
        # Update task status to completed but don't create directory
        task_manager = container.get_task_manager()
        task_manager.update_task_status(task_id, "completed")
        
        # Try to get results - should fail due to missing directory
        results_response = await test_client.get(f"/v1/pipelines/results/{task_id}")
        assert results_response.status_code == 404
        results_data = results_response.json()
        assert "detail" in results_data
        assert "directory not found" in results_data["detail"].lower()

@pytest.mark.asyncio
async def test_get_pipeline_results_artifact_error(test_client, container):
    """Test handling of artifact loading errors."""
    # Mock the pipeline execution and artifact loading error
    mock_run_pipeline = AsyncMock()
    mock_load_artifacts = MagicMock(side_effect=Exception("Failed to load artifacts"))
    
    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline), \
         patch("src.core.artifact_manager.ArtifactManager.load_artifacts", mock_load_artifacts):
        # Create task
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
        
        # Update task status to completed
        task_manager = container.get_task_manager()
        task_manager.update_task_status(task_id, "completed")
        
        # Try to get results - should fail due to artifact loading error
        results_response = await test_client.get(f"/v1/pipelines/results/{task_id}")
        assert results_response.status_code == 500
        results_data = results_response.json()
        assert "detail" in results_data
        assert "failed to load artifacts" in results_data["detail"].lower()

@pytest.mark.asyncio
async def test_get_pipeline_artifact_success(test_client, container):
    """Test getting a specific artifact file."""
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
        
        # Create task
        response = await test_client.post("/v1/pipelines/run", json=body)
        assert response.status_code == 200
        data = response.json()
        task_id = data["task_id"]
        
        # Create mock artifacts
        task_dir = container.get_task_manager().get_task_dir(task_id)
        json_dir = task_dir / "json"
        text_dir = task_dir / "text"
        json_dir.mkdir(parents=True)
        text_dir.mkdir(parents=True)
        
        # Create test files
        summary_data = {"summary": "Test summary"}
        (json_dir / "summary.json").write_text(json.dumps(summary_data))
        (text_dir / "transcript.txt").write_text("Test transcript")
        
        # Update task status to completed
        task_manager = container.get_task_manager()
        task_manager.update_task_status(task_id, "completed")
        
        # Get JSON artifact
        json_response = await test_client.get(f"/v1/pipelines/artifacts/{task_id}/json/summary.json")
        assert json_response.status_code == 200
        assert json_response.headers["content-type"] == "application/json"
        assert json_response.json() == summary_data
        
        # Get text artifact
        text_response = await test_client.get(f"/v1/pipelines/artifacts/{task_id}/text/transcript.txt")
        assert text_response.status_code == 200
        assert text_response.headers["content-type"] == "text/plain"
        assert text_response.text == "Test transcript"

@pytest.mark.asyncio
async def test_get_pipeline_artifact_not_found(test_client, container):
    """Test getting a nonexistent artifact file."""
    # Mock the pipeline execution
    mock_run_pipeline = AsyncMock()
    
    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline):
        # Create task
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
        
        # Try to get nonexistent file
        response = await test_client.get(f"/v1/pipelines/artifacts/{task_id}/json/nonexistent.json")
        assert response.status_code == 404
        data = response.json()
        assert "detail" in data
        assert "not found" in data["detail"].lower()

@pytest.mark.asyncio
async def test_get_pipeline_artifact_invalid_path(test_client, container):
    """Test getting an artifact with an invalid path (directory traversal attempt)."""
    # Mock the pipeline execution
    mock_run_pipeline = AsyncMock()
    
    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline):
        # Create task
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
        
        # Try to access file outside task directory
        response = await test_client.get(f"/v1/pipelines/artifacts/{task_id}/../../../etc/passwd")
        assert response.status_code == 400
        data = response.json()
        assert "detail" in data
        assert "invalid" in data["detail"].lower() 