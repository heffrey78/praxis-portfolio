"""Tests for hello external plugin."""

import os
import tempfile
from pathlib import Path

import pytest
from pydantic import BaseModel

from src.core.artifact_manager import ArtifactManager
from src.core.context import PipelineContext
from src.core.dependency_container import DependencyContainer


class TestHelloExternalPlugin:
    """Test cases for external hello plugin."""

    @pytest.fixture
    def plugin_path(self):
        """Get the path to test external plugins."""
        return Path(__file__).parent.parent / "test_data" / "external_plugins"

    @pytest.fixture
    def setup_external_plugin(self, plugin_path):
        """Set up environment for external plugin loading."""
        # Save original env var
        original_env = os.environ.get("PRAXIS_PLUGIN_PATHS")
        
        # Set test plugin path
        os.environ["PRAXIS_PLUGIN_PATHS"] = str(plugin_path)
        
        yield
        
        # Restore original env var
        if original_env is None:
            os.environ.pop("PRAXIS_PLUGIN_PATHS", None)
        else:
            os.environ["PRAXIS_PLUGIN_PATHS"] = original_env

    @pytest.mark.asyncio
    async def test_external_plugin_discovery(self, setup_external_plugin):
        """Test that external plugin is discovered and loaded."""
        # Create dependency container
        container = DependencyContainer()
        step_registry = container.get_step_registry()
        
        # Initialize plugin manager to ensure external plugins are loaded
        plugin_manager = container.get_plugin_manager()
        await plugin_manager.initialize()
        
        # Also ensure StepRegistry completes async registration
        if hasattr(step_registry, '_register_external_plugins_async'):
            await step_registry._register_external_plugins_async()
        
        # Check if plugin was registered
        assert step_registry.hasPlugin("hello-external")
        
        # Get plugin class
        plugin_class = step_registry.get_plugin_class("hello-external")
        assert plugin_class.NAME == "hello-external"
        assert plugin_class.VERSION == "1.0.0"
        
        # Check input/output models
        input_model = step_registry.get_input_model("hello-external")
        assert input_model is not None
        assert "name" in input_model.model_fields
        assert "greeting" in input_model.model_fields
        
        output_model = step_registry.get_output_model("hello-external")
        assert output_model is not None
        assert "message" in output_model.model_fields
        assert "source" in output_model.model_fields

    @pytest.mark.asyncio
    async def test_external_plugin_execution(self, setup_external_plugin):
        """Test that external plugin can be executed."""
        # Create dependency container
        container = DependencyContainer()
        step_registry = container.get_step_registry()
        
        # Initialize plugin manager
        plugin_manager = container.get_plugin_manager()
        await plugin_manager.initialize()
        
        # Register external plugins
        if hasattr(step_registry, '_register_external_plugins_async'):
            await step_registry._register_external_plugins_async()
        
        # Get plugin instance
        plugin = step_registry.get_plugin("hello-external")
        assert plugin is not None
        
        # Create test context
        with tempfile.TemporaryDirectory() as tmpdir:
            artifact_manager = ArtifactManager(tmpdir)
            context = PipelineContext("test_task", artifact_manager)
            context.update({
                "name": "World",
                "greeting": "Greetings"
            })
            
            # Run plugin
            result = await plugin.run(context)
            
            assert result.message == "Greetings, World! (from external plugin)"
            assert result.source == "external"

    @pytest.mark.asyncio
    async def test_external_plugin_with_default_greeting(self, setup_external_plugin):
        """Test external plugin with default greeting value."""
        # Create dependency container
        container = DependencyContainer()
        step_registry = container.get_step_registry()
        
        # Initialize plugin manager
        plugin_manager = container.get_plugin_manager()
        await plugin_manager.initialize()
        
        # Register external plugins
        if hasattr(step_registry, '_register_external_plugins_async'):
            await step_registry._register_external_plugins_async()
        
        # Get plugin instance
        plugin = step_registry.get_plugin("hello-external")
        
        # Create test context with only name (no greeting)
        with tempfile.TemporaryDirectory() as tmpdir:
            artifact_manager = ArtifactManager(tmpdir)
            context = PipelineContext("test_task", artifact_manager)
            context.update({"name": "Alice"})
            
            # Run plugin - should use default greeting
            result = await plugin.run(context)
            
            assert result.message == "Hello, Alice! (from external plugin)"
            assert result.source == "external"