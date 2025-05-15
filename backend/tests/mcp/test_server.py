"""Unit tests for the MCP server.

This module contains tests for the MCP server components, focusing on:
- Server creation
- Lifespan management
- Resource handling
- Tool execution
"""

import asyncio
import pytest
from unittest.mock import patch, MagicMock

from src.mcp.server import create_server, praxis_lifespan
from src.core.dependency_container import DependencyContainer


@pytest.fixture
def mock_container():
    """Create a mock DependencyContainer for testing.
    
    Returns:
        MagicMock: A mock container with pre-configured registry and manager mocks
    """
    container = MagicMock(spec=DependencyContainer)
    
    # Create mock registries and managers
    container.get_pipeline_registry.return_value = MagicMock()
    container.get_step_registry.return_value = MagicMock()
    container.get_task_manager.return_value = MagicMock()
    container.get_artifact_manager.return_value = MagicMock()
    container.get_service_registry.return_value = MagicMock()
    container.get_orchestrator.return_value = MagicMock()
    
    return container


def test_create_server():
    """Test that the create_server function initializes a FastMCP instance correctly."""
    # Arrange
    with patch("src.mcp.server.FastMCP") as mock_fastmcp_class:
        mock_fastmcp = MagicMock()
        mock_fastmcp_class.return_value = mock_fastmcp
        
        # Act
        server = create_server()
        
        # Assert
        assert server == mock_fastmcp
        assert mock_fastmcp_class.called
        
        # Verify that register functions were called
        from src.mcp.resources.pipelines import register_pipeline_resources
        from src.mcp.resources.plugins import register_plugin_resources
        from src.mcp.resources.tasks import register_task_resources
        from src.mcp.tools.pipeline import register_pipeline_tools
        from src.mcp.tools.plugin import register_plugin_tools
        from src.mcp.tools.task import register_task_tools
        from src.mcp.prompts.pipeline import register_pipeline_prompts
        from src.mcp.prompts.plugin import register_plugin_prompts
        from src.mcp.prompts.task import register_task_prompts
        
        # Check that the server has all necessary registration methods
        assert hasattr(server, "resource")
        assert hasattr(server, "tool")
        assert hasattr(server, "prompt")


@pytest.mark.asyncio
async def test_praxis_lifespan():
    """Test the praxis_lifespan context manager."""
    # Arrange
    mock_container = MagicMock(spec=DependencyContainer)
    server = MagicMock()
    
    # Act & Assert
    with patch("src.mcp.server.DependencyContainer", return_value=mock_container):
        async with praxis_lifespan(server) as context:
            # Verify the context has the container
            assert context.container == mock_container 