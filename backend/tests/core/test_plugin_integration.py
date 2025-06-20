"""Tests for external plugin integration with StepRegistry."""

import os
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional

import pytest
from pydantic import BaseModel

from src.core.context import PipelineContext
from src.core.dependency_container import DependencyContainer
from src.plugins.plugin_base import PluginBase


pytestmark = pytest.mark.asyncio


class TestExternalPluginIntegration:
    """Test external plugin integration through StepRegistry."""
    
    @pytest.fixture()
    def test_plugin_dir(self):
        """Create a temporary directory with a test plugin."""
        with tempfile.TemporaryDirectory() as tmpdir:
            plugin_dir = Path(tmpdir) / "test-plugin"
            plugin_dir.mkdir()
            
            # Create plugin manifest
            manifest = {
                "api_version": "praxis/v1",
                "kind": "PluginManifest",
                "metadata": {
                    "name": "test-external",
                    "version": "1.0.0",
                    "description": "Test external plugin",
                    "author": "Test"
                },
                "compatibility": {
                    "praxis": ">=1.0.0,<2.0.0",
                    "python": ">=3.8,<4.0"
                },
                "entrypoints": [
                    {
                        "name": "test-external",
                        "module": "plugin",
                        "class_name": "TestExternalPlugin"
                    }
                ],
                "capabilities": [],
                "dependencies": []
            }
            
            import yaml
            with (plugin_dir / "praxis_plugin.yaml").open("w") as f:
                yaml.dump(manifest, f)
            
            # Create plugin code
            plugin_code = '''
from pydantic import BaseModel
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext

class TestInput(BaseModel):
    text: str

class TestOutput(BaseModel):
    result: str
    source: str = "external"

class TestExternalPlugin(PluginBase):
    NAME = "test-external"
    VERSION = "1.0.0"
    DESCRIPTION = "Test external plugin"
    
    InputModel = TestInput
    OutputModel = TestOutput
    
    async def initialize(self) -> None:
        pass
    
    async def cleanup(self) -> None:
        pass
    
    async def run(self, context: PipelineContext) -> TestOutput:
        inputs = self.InputModel(**context.get_data())
        return TestOutput(result=f"External: {inputs.text}")
'''
            
            (plugin_dir / "plugin.py").write_text(plugin_code)
            
            yield tmpdir
    
    async def test_external_plugin_registration(self, test_plugin_dir):
        """Test that external plugins are registered in StepRegistry."""
        # Set environment variable to point to test plugin directory
        os.environ["PRAXIS_PLUGIN_PATHS"] = test_plugin_dir
        
        try:
            # Create dependency container which initializes PluginManager and StepRegistry
            container = DependencyContainer()
            step_registry = container.get_step_registry()
            
            # Ensure async initialization completes
            plugin_manager = container.get_plugin_manager()
            await plugin_manager.initialize()
            
            # Also ensure StepRegistry completes async registration
            if hasattr(step_registry, '_register_external_plugins_async'):
                await step_registry._register_external_plugins_async()
            
            # Check if external plugin was registered
            assert step_registry.hasPlugin("test-external"), "External plugin should be registered"
            
            # Get plugin class
            plugin_class = step_registry.get_plugin_class("test-external")
            assert plugin_class.NAME == "test-external"
            
            # Check input/output models
            input_model = step_registry.get_input_model("test-external")
            assert input_model is not None
            assert "text" in input_model.model_fields
            
            output_model = step_registry.get_output_model("test-external")
            assert output_model is not None
            assert "result" in output_model.model_fields
            
        finally:
            # Clean up environment variable
            del os.environ["PRAXIS_PLUGIN_PATHS"]
    
    async def test_external_plugin_execution(self, test_plugin_dir):
        """Test that external plugins can be executed."""
        os.environ["PRAXIS_PLUGIN_PATHS"] = test_plugin_dir
        
        try:
            # Create dependency container
            container = DependencyContainer()
            step_registry = container.get_step_registry()
            
            # Ensure async initialization completes
            plugin_manager = container.get_plugin_manager()
            await plugin_manager.initialize()
            
            # Also ensure StepRegistry completes async registration
            if hasattr(step_registry, '_register_external_plugins_async'):
                await step_registry._register_external_plugins_async()
            
            # Get plugin instance
            plugin = step_registry.get_plugin("test-external")
            assert plugin is not None
            
            # Create test context
            from src.core.artifact_manager import ArtifactManager
            with tempfile.TemporaryDirectory() as artifacts_dir:
                artifact_manager = ArtifactManager(artifacts_dir)
                context = PipelineContext("test_task", artifact_manager)
                context.update({"text": "Hello from test"})
                
                # Run plugin
                result = await plugin.run(context)
                
                assert result.result == "External: Hello from test"
                assert result.source == "external"
                
        finally:
            del os.environ["PRAXIS_PLUGIN_PATHS"]
    
    async def test_internal_plugins_take_precedence(self, test_plugin_dir):
        """Test that internal plugins take precedence over external ones with same name."""
        # Create an external plugin with same name as internal one
        plugin_dir = Path(test_plugin_dir) / "echo"
        plugin_dir.mkdir()
        
        manifest = {
            "api_version": "praxis/v1",
            "kind": "PluginManifest",
            "metadata": {
                "name": "echo",  # Same name as internal echo plugin
                "version": "2.0.0",
                "description": "External echo plugin",
                "author": "Test"
            },
            "compatibility": {
                "praxis": ">=1.0.0,<2.0.0",
                "python": ">=3.8,<4.0"
            },
            "entrypoints": [{
                "name": "echo",
                "module": "plugin",
                "class_name": "ExternalEchoPlugin"
            }],
            "capabilities": [],
            "dependencies": []
        }
        
        import yaml
        with (plugin_dir / "praxis_plugin.yaml").open("w") as f:
            yaml.dump(manifest, f)
        
        # Create conflicting external plugin
        plugin_code = '''
from pydantic import BaseModel
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext

class EchoInput(BaseModel):
    value: str

class EchoOutput(BaseModel):
    value: str

class ExternalEchoPlugin(PluginBase):
    NAME = "echo"
    VERSION = "2.0.0"
    DESCRIPTION = "External echo plugin"
    
    InputModel = EchoInput
    OutputModel = EchoOutput
    
    async def initialize(self) -> None:
        pass
    
    async def cleanup(self) -> None:
        pass
    
    async def run(self, context: PipelineContext) -> EchoOutput:
        return EchoOutput(value="EXTERNAL ECHO")
'''
        
        (plugin_dir / "plugin.py").write_text(plugin_code)
        
        os.environ["PRAXIS_PLUGIN_PATHS"] = test_plugin_dir
        
        try:
            container = DependencyContainer()
            step_registry = container.get_step_registry()
            
            # Ensure async initialization completes
            plugin_manager = container.get_plugin_manager()
            await plugin_manager.initialize()
            
            # Also ensure StepRegistry completes async registration
            if hasattr(step_registry, '_register_external_plugins_async'):
                await step_registry._register_external_plugins_async()
            
            # Get echo plugin - should be internal one
            plugin_class = step_registry.get_plugin_class("echo")
            
            # Internal echo plugin has VERSION "0.1.0"
            assert plugin_class.VERSION == "0.1.0", "Internal plugin should take precedence"
            
        finally:
            del os.environ["PRAXIS_PLUGIN_PATHS"]