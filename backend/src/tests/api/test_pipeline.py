"""
Tests for the pipeline REST API endpoints.

This module contains tests for the pipeline-related REST API endpoints, including:
- Listing all pipelines
- Getting a specific pipeline by ID
"""

import pytest
import httpx
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient
from src.main import app
from pathlib import Path
import json
from src.core.dependency_container import DependencyContainer
from src.core.pipeline_definition import PipelineDefinition, ParamDefinition, StepConfig

@pytest.fixture
async def test_client():
    """Create a FastAPI test client."""
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost") as client:
        yield client

@pytest.fixture
def mock_pipeline_registry(mocker):
    """Fixture to create a mock pipeline registry with test data."""
    # Create a sample pipeline for testing
    test_pipeline = PipelineDefinition(
        id="test_pipeline",
        name="Test Pipeline",
        description="A pipeline for testing",
        params=[
            ParamDefinition(
                name="test_param",
                required=True,
                description="A test parameter",
                type="string"
            )
        ],
        steps=[
            StepConfig(
                name="test_step",
                plugin="test_plugin",
                depends_on=[],
                fail_on_error=True
            )
        ]
    )
    
    # Create mock registry
    mock_registry = mocker.MagicMock()
    mock_registry.get_all.return_value = {"test_pipeline": test_pipeline}
    mock_registry.get.return_value = test_pipeline
    
    # Patch the DependencyContainer to use our mock registry
    mocker.patch.object(
        DependencyContainer,
        "get_pipeline_registry",
        return_value=mock_registry
    )
    
    return mock_registry

@pytest.mark.asyncio
async def test_list_pipelines(test_client, mock_pipeline_registry):
    """
    Test listing all available pipelines.
    
    Given: A configured pipeline registry with test data
    When: Making a GET request to /api/v1/pipelines
    Then: Should return a list of all available pipelines with correct structure
    """
    # Act
    response = await test_client.get("/api/v1/pipelines")
    
    # Assert
    assert response.status_code == 200
    pipelines = response.json()
    assert isinstance(pipelines, list)
    assert len(pipelines) == 1
    
    pipeline = pipelines[0]
    assert pipeline["id"] == "test_pipeline"
    assert pipeline["name"] == "Test Pipeline"
    assert pipeline["description"] == "A pipeline for testing"
    
    # Check params structure
    assert len(pipeline["params"]) == 1
    param = pipeline["params"][0]
    assert param["name"] == "test_param"
    assert param["required"] is True
    assert param["description"] == "A test parameter"
    assert param["type"] == "string"
    
    # Check steps structure
    assert len(pipeline["steps"]) == 1
    step = pipeline["steps"][0]
    assert step["name"] == "test_step"
    assert step["plugin"] == "test_plugin"
    assert step["depends_on"] == []
    assert step["fail_on_error"] is True

@pytest.mark.asyncio
async def test_get_pipeline_by_id(test_client, mock_pipeline_registry):
    """
    Test getting a specific pipeline by ID.
    
    Given: A configured pipeline registry with test data
    When: Making a GET request to /api/v1/pipelines/{pipeline_id}
    Then: Should return the specific pipeline with correct structure
    """
    # Act
    response = await test_client.get("/api/v1/pipelines/test_pipeline")
    
    # Assert
    assert response.status_code == 200
    pipeline = response.json()
    
    assert pipeline["id"] == "test_pipeline"
    assert pipeline["name"] == "Test Pipeline"
    assert pipeline["description"] == "A pipeline for testing"
    
    # Check params structure
    assert len(pipeline["params"]) == 1
    param = pipeline["params"][0]
    assert param["name"] == "test_param"
    assert param["required"] is True
    assert param["description"] == "A test parameter"
    assert param["type"] == "string"
    
    # Check steps structure
    assert len(pipeline["steps"]) == 1
    step = pipeline["steps"][0]
    assert step["name"] == "test_step"
    assert step["plugin"] == "test_plugin"
    assert step["depends_on"] == []
    assert step["fail_on_error"] is True

@pytest.mark.asyncio
async def test_get_pipeline_not_found(test_client, mock_pipeline_registry):
    """
    Test getting a non-existent pipeline.
    
    Given: A configured pipeline registry with test data
    When: Making a GET request for a non-existent pipeline ID
    Then: Should return a 404 error
    """
    # Configure mock to return None for unknown pipeline
    mock_pipeline_registry.get.return_value = None
    
    # Act
    response = await test_client.get("/api/v1/pipelines/nonexistent")
    
    # Assert
    assert response.status_code == 404
    error = response.json()
    assert error["detail"] == "Pipeline 'nonexistent' not found"

@pytest.mark.asyncio
async def test_run_dynamic_pipeline(test_client, container):
    """Test the pipeline run endpoint with background task execution"""
    # Mock the pipeline execution to prevent actual execution
    mock_run_pipeline = AsyncMock()
    task_manager = container.get_task_manager()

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

    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline):
        response = await test_client.post("/api/v1/pipelines/run", json=body)
        assert response.status_code == 200

        data = response.json()
        assert "task_id" in data
        assert "status" in data
        assert data["status"] == "created"  # Initial status should be "created"

        # Test status endpoint
        task_id = data["task_id"]
        status_response = await test_client.get(f"/api/v1/pipelines/status/{task_id}")
        assert status_response.status_code == 200

        status_data = status_response.json()
        assert status_data["full_id"] == task_id
        assert status_data["pipeline_id"] == "youtube_basic"
        assert status_data["status"] == "created"

@pytest.mark.asyncio
async def test_run_dynamic_pipeline_invalid_pipeline(test_client, container):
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
    
    response = await test_client.post("/api/v1/pipelines/run", json=body)
    assert response.status_code == 404
    data = response.json()
    assert "detail" in data
    assert "not found" in data["detail"].lower()

@pytest.mark.asyncio
async def test_get_pipeline_status_not_found(test_client, container):
    """Test getting status for a nonexistent task"""
    response = await test_client.get("/api/v1/pipelines/status/nonexistent")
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
        
        response = await test_client.post("/api/v1/pipelines/run", json=body)
        assert response.status_code == 200
        data = response.json()
        task_id = data["task_id"]
        
        # Get status using short ID
        short_id = task_id[:8]
        status_response = await test_client.get(f"/api/v1/pipelines/status/{short_id}")
        assert status_response.status_code == 200
        
        status_data = status_response.json()
        assert status_data["id"] == short_id
        assert status_data["full_id"] == task_id 

@pytest.mark.asyncio
async def test_get_pipeline_results_success(test_client, container):
    """Test getting results from a completed pipeline run."""
    # Mock the pipeline execution
    mock_run_pipeline = AsyncMock()
    task_manager = container.get_task_manager()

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

    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline):
        # Create task
        response = await test_client.post("/api/v1/pipelines/run", json=body)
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
        task_manager.update_task_status(task_id, "completed")

        # Get results
        results_response = await test_client.get(f"/api/v1/pipelines/results/{task_id}")
        assert results_response.status_code == 200

        results_data = results_response.json()
        assert "summary" in results_data
        assert results_data["summary"]["summary"] == "Test summary"

@pytest.mark.asyncio
async def test_get_pipeline_results_not_completed(test_client, container):
    """Test getting results for a task that hasn't completed."""
    # Mock the pipeline execution
    mock_run_pipeline = AsyncMock()
    task_manager = container.get_task_manager()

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

    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline):
        response = await test_client.post("/api/v1/pipelines/run", json=body)
        assert response.status_code == 200
        data = response.json()
        task_id = data["task_id"]

        # Try to get results while task is still in "created" state
        results_response = await test_client.get(f"/api/v1/pipelines/results/{task_id}")
        assert results_response.status_code == 400

@pytest.mark.asyncio
async def test_get_pipeline_results_missing_directory(test_client, container):
    """Test handling of missing task directory."""
    # Mock the pipeline execution
    mock_run_pipeline = AsyncMock()
    task_manager = container.get_task_manager()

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

    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline):
        response = await test_client.post("/api/v1/pipelines/run", json=body)
        assert response.status_code == 200
        data = response.json()
        task_id = data["task_id"]

        # Update task status to completed but don't create directory
        task_manager.update_task_status(task_id, "completed")

        # Try to get results
        results_response = await test_client.get(f"/api/v1/pipelines/results/{task_id}")
        assert results_response.status_code == 404

@pytest.mark.asyncio
async def test_get_pipeline_results_artifact_error(test_client, container):
    """Test handling of artifact loading errors."""
    # Mock the pipeline execution and artifact loading error
    mock_run_pipeline = AsyncMock()
    task_manager = container.get_task_manager()
    mock_read_artifact = MagicMock(side_effect=Exception("Failed to load artifacts"))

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

    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline), \
         patch("src.core.artifact_manager.ArtifactManager.read_artifact", mock_read_artifact):
        response = await test_client.post("/api/v1/pipelines/run", json=body)
        assert response.status_code == 200
        data = response.json()
        task_id = data["task_id"]

        # Update task status to completed
        task_manager.update_task_status(task_id, "completed")

        # Create task directory and metadata
        task_dir = container.get_task_manager().get_task_dir(task_id)
        task_dir.mkdir(parents=True, exist_ok=True)
        (task_dir / "metadata.json").write_text('{"status": "completed"}')

        # Try to get results
        results_response = await test_client.get(f"/api/v1/pipelines/results/{task_id}")
        assert results_response.status_code == 500

@pytest.mark.asyncio
async def test_get_pipeline_artifact_success(test_client, container):
    """Test getting a specific artifact file."""
    # Mock the pipeline execution
    mock_run_pipeline = AsyncMock()
    task_manager = container.get_task_manager()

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

    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline):
        # Create task
        response = await test_client.post("/api/v1/pipelines/run", json=body)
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
        task_manager.update_task_status(task_id, "completed")

        # Get artifact
        artifact_response = await test_client.get(f"/api/v1/pipelines/artifacts/{task_id}/json/summary.json")
        assert artifact_response.status_code == 200
        assert artifact_response.json() == summary_data

@pytest.mark.asyncio
async def test_get_pipeline_artifact_not_found(test_client, container):
    """Test getting a nonexistent artifact file."""
    # Mock the pipeline execution
    mock_run_pipeline = AsyncMock()
    task_manager = container.get_task_manager()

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
        
        response = await test_client.post("/api/v1/pipelines/run", json=body)
        assert response.status_code == 200
        data = response.json()
        task_id = data["task_id"]
        
        # Try to get nonexistent file
        response = await test_client.get(f"/api/v1/pipelines/artifacts/{task_id}/json/nonexistent.json")
        assert response.status_code == 404
        data = response.json()
        assert "detail" in data
        assert "not found" in data["detail"].lower()

@pytest.mark.asyncio
async def test_get_pipeline_artifact_invalid_path(test_client, container):
    """Test getting an artifact with an invalid path (directory traversal attempt)."""
    # Mock the pipeline execution
    mock_run_pipeline = AsyncMock()
    task_manager = container.get_task_manager()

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

    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline):
        response = await test_client.post("/api/v1/pipelines/run", json=body)
        assert response.status_code == 200
        data = response.json()
        task_id = data["task_id"]

        # Try to access file outside task directory
        response = await test_client.get(f"/api/v1/pipelines/artifacts/{task_id}/../../../etc/passwd")
        assert response.status_code == 400

@pytest.mark.asyncio
async def test_list_processed_pipelines(test_client, container):
    """Test listing all processed pipelines."""
    # Mock the pipeline execution
    mock_run_pipeline = AsyncMock()
    task_manager = container.get_task_manager()

    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline):
        # Create a few test tasks
        task_ids = []
        for i in range(3):
            body = {
                "base_pipeline": "youtube_basic",
                "url": f"https://youtu.be/example{i}",
                "structuredOverview": True,
                "sections": True,
                "qaGeneration": False,
                "contentSummary": True,
                "sectionSummaries": False,
                "overwriteExisting": False,
                "whisperModel": "tiny",
                "languageModel": "gpt-4"
            }

            response = await test_client.post("/api/v1/pipelines/run", json=body)
            assert response.status_code == 200
            data = response.json()
            task_ids.append(data["task_id"])

            # Update task status to completed
            task_manager.update_task_status(data["task_id"], "completed")

        # List processed pipelines
        response = await test_client.get("/api/v1/pipelines/processed")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 3  # There might be other tasks from previous tests
        
        # Verify our tasks are in the list
        found_tasks = [task for task in data if task["full_id"] in task_ids]
        assert len(found_tasks) == 3

@pytest.mark.asyncio
async def test_list_processed_pipelines_empty(test_client, container):
    """Test listing processed pipelines when none exist."""
    # Ensure task history is empty
    task_manager = container.get_task_manager()
    if task_manager.history_file.exists():
        task_manager.history_file.write_text('{"tasks": {}}')

    response = await test_client.get("/api/v1/pipelines/processed")
    assert response.status_code == 200

    data = response.json()
    assert isinstance(data, list)
    assert len(data) == 0 