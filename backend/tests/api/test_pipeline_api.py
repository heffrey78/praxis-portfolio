"""
API tests for pipeline endpoints following the Gherkin-style test structure.

This module contains integration tests for the pipeline-related REST API endpoints
using the Arrange-Act-Assert pattern with Given/When/Then style comments.
"""

import pytest
import httpx
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient
from pathlib import Path
import json
import uuid
from typing import Dict, Any, Optional

from src.main import app
from src.core.dependency_container import DependencyContainer
from src.core.pipeline_definition import PipelineDefinition, ParamDefinition, StepConfig

# Note: Warning filters are now handled globally in conftest.py


class BaseApiTest:
    """Base class for API tests with common fixtures and utilities."""
    
    @pytest.fixture
    def test_pipeline_definition(self) -> PipelineDefinition:
        """Fixture to create a sample pipeline for testing."""
        return PipelineDefinition(
            id="youtube_basic",
            name="YouTube Basic Pipeline",
            description="Downloads and processes a YouTube video",
            params=[
                ParamDefinition(
                    name="video_url",
                    required=True,
                    description="URL of the YouTube video to process",
                    type="string"
                )
            ],
            steps=[
                StepConfig(
                    name="download",
                    plugin="video_download",
                    depends_on=[],
                    fail_on_error=True
                ),
                StepConfig(
                    name="transcribe",
                    plugin="audio_transcribe",
                    depends_on=["download"],
                    fail_on_error=True
                )
            ]
        )
    
    @pytest.fixture
    def mock_pipeline_registry(self, mocker, test_pipeline_definition):
        """Fixture to create a mock pipeline registry with test data."""
        # Create mock registry
        mock_registry = mocker.MagicMock()
        mock_registry.get_all.return_value = {"youtube_basic": test_pipeline_definition}
        mock_registry.get.return_value = test_pipeline_definition
        
        # Patch the DependencyContainer to use our mock registry
        mocker.patch.object(
            DependencyContainer,
            "get_pipeline_registry",
            return_value=mock_registry
        )
        
        return mock_registry
    
    @pytest.fixture
    def container(self, mocker, mock_pipeline_registry, tmp_path):
        """Fixture to create a container with mocked components for testing."""
        # Set up a test-specific artifact directory
        artifacts_dir = tmp_path / "artifacts"
        artifacts_dir.mkdir()
        
        # Create the container instance with test config
        container = DependencyContainer({
            "artifacts_dir": str(artifacts_dir),
            "openai_api_key": "test"
        })
        
        # Mock the orchestrator to prevent actual pipeline execution
        mock_orchestrator = mocker.MagicMock()
        mock_orchestrator.run_pipeline = AsyncMock()
        mocker.patch.object(
            container,
            "get_orchestrator",
            return_value=mock_orchestrator
        )
        
        # Ensure we use the real TaskManager with our test directory
        task_manager = container.get_task_manager()
        
        # Clean any existing test tasks
        if task_manager.history_file.exists():
            task_manager.history_file.write_text('{"tasks": {}}')
        
        return container
    
    @pytest.fixture
    async def test_client(self, container):
        """Create a FastAPI test client that uses the same container instance."""
        # Inject the container into the app.state so endpoints will use it
        app.state.container = container
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost") as client:
            yield client
    
    def generate_task_id(self) -> str:
        """Generate a unique task ID for testing."""
        return str(uuid.uuid4())
    
    async def create_test_task(self, task_manager, pipeline_id: str = "youtube_basic", status: str = "created") -> str:
        """Helper to create a test task with specified status."""
        task_id = self.generate_task_id()
        params = {
            "base_pipeline": pipeline_id,
            "url": "https://youtu.be/example",
            "contentSummary": True
        }
        
        # Create task
        task_manager.create_task(pipeline_id=pipeline_id, params=params, task_id=task_id)
        
        # Set status if not default
        if status != "created":
            task_manager.update_task_status(task_id, status)
            
        return task_id


class TestListPipelines(BaseApiTest):
    """
    Feature: List Available Pipelines
      As a user
      I want to retrieve all available pipeline definitions
      So that I can see what pipelines I can run
    """
    
    @pytest.mark.asyncio
    async def test_list_all_pipelines(self, test_client, mock_pipeline_registry, test_pipeline_definition):
        """
        Scenario: Retrieve all pipeline definitions
          Given the API server is running
          When I send a GET request to "/api/v1/pipelines"
          Then I should receive a 200 OK response
          And the response should contain a list of pipeline definitions
          And each pipeline should have id, name, description, params and steps
        """
        # --- AAA: Arrange, Act, Assert ---
        
        # Given: API server is running with mock registry containing test pipeline
        # (handled by fixtures)
        
        # When: Sending a GET request to list all pipelines
        response = await test_client.get("/api/v1/pipelines")
        
        # Then: Response should be successful with correct data
        assert response.status_code == 200
        
        # Parse JSON response
        pipelines = response.json()
        
        # Verify response structure
        assert isinstance(pipelines, list)
        assert len(pipelines) == 1
        
        # Get the first (and only) pipeline from the response
        pipeline = pipelines[0]
        
        # Verify pipeline has all required fields
        assert pipeline["id"] == test_pipeline_definition.id
        assert pipeline["name"] == test_pipeline_definition.name
        assert pipeline["description"] == test_pipeline_definition.description
        
        # Verify params structure
        assert isinstance(pipeline["params"], list)
        assert len(pipeline["params"]) == 1
        param = pipeline["params"][0]
        assert param["name"] == "video_url"
        assert param["required"] is True
        assert "description" in param
        assert param["type"] == "string"
        
        # Verify steps structure
        assert isinstance(pipeline["steps"], list)
        assert len(pipeline["steps"]) == 2
        
        # Verify first step
        step1 = pipeline["steps"][0]
        assert step1["name"] == "download"
        assert step1["plugin"] == "video_download"
        assert step1["depends_on"] == []
        assert step1["fail_on_error"] is True
        
        # Verify second step with dependency
        step2 = pipeline["steps"][1]
        assert step2["name"] == "transcribe"
        assert step2["plugin"] == "audio_transcribe"
        assert step2["depends_on"] == ["download"]
        assert step2["fail_on_error"] is True 


class TestGetPipeline(BaseApiTest):
    """
    Feature: Retrieve Pipeline Definition
      As a user
      I want to retrieve a specific pipeline definition by ID
      So that I can see its details and required parameters
    """
    
    @pytest.mark.asyncio
    async def test_get_pipeline_by_id(self, test_client, mock_pipeline_registry, test_pipeline_definition):
        """
        Scenario: Retrieve a specific pipeline definition by ID
          Given the API server is running
          And a pipeline with ID "youtube_basic" exists
          When I send a GET request to "/api/v1/pipelines/youtube_basic"
          Then I should receive a 200 OK response
          And the response should contain the pipeline definition details
        """
        # --- AAA: Arrange, Act, Assert ---
        
        # Given: API server is running with mock registry containing test pipeline
        # (handled by fixtures)
        
        # When: Sending a GET request to retrieve a specific pipeline
        pipeline_id = "youtube_basic"
        response = await test_client.get(f"/api/v1/pipelines/{pipeline_id}")
        
        # Then: Response should be successful
        assert response.status_code == 200
        
        # Parse JSON response
        pipeline = response.json()
        
        # Verify pipeline has all required fields
        assert pipeline["id"] == test_pipeline_definition.id
        assert pipeline["name"] == test_pipeline_definition.name
        assert pipeline["description"] == test_pipeline_definition.description
        
        # Verify params structure
        assert isinstance(pipeline["params"], list)
        assert len(pipeline["params"]) == 1
        param = pipeline["params"][0]
        assert param["name"] == "video_url"
        assert param["required"] is True
        assert "description" in param
        assert param["type"] == "string"
        
        # Verify steps structure
        assert isinstance(pipeline["steps"], list)
        assert len(pipeline["steps"]) == 2
        
        # Verify steps details
        download_step = next(step for step in pipeline["steps"] if step["name"] == "download")
        assert download_step["plugin"] == "video_download"
        assert download_step["depends_on"] == []
        assert download_step["fail_on_error"] is True
        
        transcribe_step = next(step for step in pipeline["steps"] if step["name"] == "transcribe")
        assert transcribe_step["plugin"] == "audio_transcribe"
        assert transcribe_step["depends_on"] == ["download"]
        assert transcribe_step["fail_on_error"] is True
    
    @pytest.mark.asyncio
    async def test_get_nonexistent_pipeline(self, test_client, mock_pipeline_registry):
        """
        Scenario: Attempt to retrieve a nonexistent pipeline definition
          Given the API server is running
          When I send a GET request to "/api/v1/pipelines/nonexistent_pipeline"
          Then I should receive a 404 Not Found response
          And the response should contain an appropriate error message
        """
        # --- AAA: Arrange, Act, Assert ---
        
        # Given: Set up mock_pipeline_registry to return None for nonexistent pipeline
        mock_pipeline_registry.get.return_value = None
        
        # When: Sending a GET request with a nonexistent pipeline ID
        nonexistent_id = "nonexistent_pipeline"
        response = await test_client.get(f"/api/v1/pipelines/{nonexistent_id}")
        
        # Then: Response should be a 404 Not Found with error details
        assert response.status_code == 404
        
        # Verify error response structure
        error_response = response.json()
        assert "detail" in error_response
        assert nonexistent_id in error_response["detail"]


class TestPipelineYamlEndpoints(BaseApiTest):
    @pytest.mark.asyncio
    async def test_list_pipeline_yaml(self, test_client, mock_pipeline_registry, test_pipeline_definition):
        response = await test_client.get("/api/v1/pipelines/yaml")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert data[0]["id"] == test_pipeline_definition.id
        assert isinstance(data[0]["yaml"], str)

    @pytest.mark.asyncio
    async def test_get_pipeline_yaml(self, test_client, mock_pipeline_registry, test_pipeline_definition):
        response = await test_client.get(f"/api/v1/pipelines/{test_pipeline_definition.id}/yaml")
        assert response.status_code == 200
        body = response.json()
        assert body["id"] == test_pipeline_definition.id
        assert isinstance(body["yaml"], str)


class TestRunPipeline(BaseApiTest):
    """
    Feature: Run Pipeline
      As a user
      I want to run a pipeline with specific parameters
      So that I can process my data according to the pipeline definition
    """
    
    @pytest.mark.asyncio
    async def test_run_pipeline_success(self, test_client, container, mocker, test_pipeline_definition):
        """
        Scenario: Successfully run a pipeline with valid parameters
          Given the API server is running
          And a pipeline with ID "youtube_basic" exists
          When I send a POST request to "/api/v1/pipelines/run" with valid parameters
          Then I should receive a 200 OK response
          And the response should contain a task ID
          And a task should be created in the TaskManager
        """
        # --- AAA: Arrange, Act, Assert ---
        
        # Given: API server is running with a valid pipeline
        # Set up task tracking
        pipeline_id = "youtube_basic"
        task_manager = container.get_task_manager()
        task_spy = mocker.spy(task_manager, 'create_task')
        
        # Set up orchestrator mock to allow running the pipeline
        orchestrator = container.get_orchestrator()
        
        # Prepare request parameters
        params = {
            "base_pipeline": pipeline_id,
            "url": "https://www.youtube.com/watch?v=example",
            "contentSummary": True,
            "sections": False,
            "structuredOverview": False,
            "qaGeneration": False,
            "sectionSummaries": False,
            "overwriteExisting": False,
            "whisperModel": "tiny",
            "languageModel": "gpt-4"
        }
        
        # Patch DependencyContainer creation to return our test container
        # This ensures that the endpoint uses our container instead of creating a new one
        original_init = DependencyContainer.__init__
        
        def patched_init(self, config=None):
            if isinstance(self, DependencyContainer):
                # For any real call to DependencyContainer constructor,
                # just point 'self' to our test container
                self.__dict__ = container.__dict__
                # Skip actual initialization
                return None
            return original_init(self, config)
        
        with patch.object(DependencyContainer, '__init__', new=patched_init):
            # When: Sending a request to run the pipeline with valid parameters
            response = await test_client.post(
                "/api/v1/pipelines/run", 
                json=params
            )
            
            # Then: Response should indicate success (200 OK)
            assert response.status_code == 200
            
            # Verify response contains task ID and status
            response_data = response.json()
            assert "task_id" in response_data
            assert "status" in response_data
            
            task_id = response_data["task_id"]
            assert uuid.UUID(task_id, version=4)  # Valid UUID format
            
            # Verify task was created in the TaskManager
            task_spy.assert_called_once()
            
            # Verify the task was created with the correct pipeline ID
            assert task_spy.call_args[1]["pipeline_id"] == pipeline_id
            
            # Verify the task exists in the task manager
            task_details = task_manager.get_task_details(task_id)
            assert task_details is not None
            assert task_details["pipeline_id"] == pipeline_id
            
            # Task status can be created, running, or completed depending on execution timing
            assert task_details["status"] in ["created", "running", "completed", "failed"]
            
            # Verify params were passed correctly
            task_params = task_details["params"]
            assert "video_url" in task_params
            assert task_params["video_url"] == "https://www.youtube.com/watch?v=example"
    
    @pytest.mark.asyncio
    async def test_run_pipeline_missing_required_param(self, test_client, container, test_pipeline_definition):
        """
        Scenario: Attempt to run a pipeline with missing required parameter
          Given the API server is running
          And a pipeline with ID "youtube_basic" exists with a required parameter "video_url"
          When I send a POST request to "/api/v1/pipelines/run" without the required parameter
          Then I should receive a 422 Unprocessable Entity response
          And the response should contain validation error details
        """
        # --- AAA: Arrange, Act, Assert ---
        
        # Given: API server is running with a pipeline that has required params
        
        # When: Sending a run request with missing required parameter
        params = {
            "base_pipeline": "youtube_basic"
            # Missing required url parameter
        }
        
        response = await test_client.post(
            "/api/v1/pipelines/run", 
            json=params
        )
        
        # Then: Response should indicate validation error (422)
        assert response.status_code == 422
        
        # Verify error response includes validation details
        error_data = response.json()
        assert "detail" in error_data
        
        # Find the validation error for the missing parameter
        found_error = False
        # The error message should now be about missing params
        error_detail = error_data["detail"]
        if isinstance(error_detail, str) and "Missing required parameters" in error_detail and "video_url" in error_detail:
             found_error = True
        # Handle potential list format from FastAPI validation
        elif isinstance(error_detail, list) and error_detail:
             if "Missing required parameters" in str(error_detail[0]) and "video_url" in str(error_detail[0]):
                  found_error = True

    
        assert found_error, f"Validation error should mention missing 'video_url'. Got: {error_detail}"
    
    @pytest.mark.asyncio
    async def test_run_nonexistent_pipeline(self, test_client, mock_pipeline_registry):
        """
        Scenario: Attempt to run a nonexistent pipeline
          Given the API server is running
          When I send a POST request to "/api/v1/pipelines/run" with a nonexistent pipeline ID
          Then I should receive a 404 Not Found response
          And the response should contain an appropriate error message
        """
        # --- AAA: Arrange, Act, Assert ---
        
        # Given: Configure mock to return None for nonexistent pipeline
        nonexistent_id = "nonexistent_pipeline"
        mock_pipeline_registry.get.return_value = None
        
        # When: Sending a run request for a nonexistent pipeline
        params = {
            "base_pipeline": nonexistent_id,
            "url": "https://www.youtube.com/watch?v=example",
            "contentSummary": True
        }
        
        response = await test_client.post(
            "/api/v1/pipelines/run", 
            json=params
        )
        
        # Then: Response should be a 404 Not Found
        assert response.status_code == 404
        
        # Verify error response structure
        error_response = response.json()
        assert "detail" in error_response
        assert nonexistent_id in error_response["detail"] 