"""
Tests for the pipeline GraphQL endpoints.

This module contains tests for the pipeline-related GraphQL queries, including:
- Listing all pipelines
- Getting a specific pipeline by ID
"""

import pytest
import httpx
from src.main import app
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
    Test listing all available pipelines via GraphQL.
    
    Given: A configured pipeline registry with test data
    When: Making a GraphQL query for all pipelines
    Then: Should return a list of all available pipelines with correct structure
    """
    # Arrange
    query = """
    query {
        pipelines {
            id
            name
            description
            params {
                name
                required
                description
                type
                default
            }
            steps {
                name
                plugin
                dependsOn
                failOnError
            }
        }
    }
    """
    
    # Act
    response = await test_client.post("/graphql", json={"query": query})
    
    # Assert
    assert response.status_code == 200
    data = response.json()
    assert "errors" not in data
    
    pipelines = data["data"]["pipelines"]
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
    assert param["default"] is None
    
    # Check steps structure
    assert len(pipeline["steps"]) == 1
    step = pipeline["steps"][0]
    assert step["name"] == "test_step"
    assert step["plugin"] == "test_plugin"
    assert step["dependsOn"] == []
    assert step["failOnError"] is True

@pytest.mark.asyncio
async def test_get_pipeline_by_id(test_client, mock_pipeline_registry):
    """
    Test getting a specific pipeline by ID via GraphQL.
    
    Given: A configured pipeline registry with test data
    When: Making a GraphQL query for a specific pipeline
    Then: Should return the specific pipeline with correct structure
    """
    # Arrange
    query = """
    query {
        pipeline(id: "test_pipeline") {
            id
            name
            description
            params {
                name
                required
                description
                type
                default
            }
            steps {
                name
                plugin
                dependsOn
                failOnError
            }
        }
    }
    """
    
    # Act
    response = await test_client.post("/graphql", json={"query": query})
    
    # Assert
    assert response.status_code == 200
    data = response.json()
    assert "errors" not in data
    
    pipeline = data["data"]["pipeline"]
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
    assert param["default"] is None
    
    # Check steps structure
    assert len(pipeline["steps"]) == 1
    step = pipeline["steps"][0]
    assert step["name"] == "test_step"
    assert step["plugin"] == "test_plugin"
    assert step["dependsOn"] == []
    assert step["failOnError"] is True

@pytest.mark.asyncio
async def test_get_pipeline_not_found(test_client, mock_pipeline_registry):
    """
    Test getting a non-existent pipeline via GraphQL.
    
    Given: A configured pipeline registry with test data
    When: Making a GraphQL query for a non-existent pipeline ID
    Then: Should return null for the pipeline field
    """
    # Arrange
    mock_pipeline_registry.get.return_value = None
    query = """
    query {
        pipeline(id: "nonexistent") {
            id
            name
            description
        }
    }
    """
    
    # Act
    response = await test_client.post("/graphql", json={"query": query})
    
    # Assert
    assert response.status_code == 200
    data = response.json()
    assert "errors" not in data
    assert data["data"]["pipeline"] is None 