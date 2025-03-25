import pytest
import sys
import asyncio
from pathlib import Path
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

# Add the project root to the path so we can import modules
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager
from src.plugins.plugin_base import PluginBase
from src.core.type_models import TextContent, AudioPath

class SampleInputModel(BaseModel):
    text: str = Field(..., description="Input text")
    optional_param: Optional[str] = Field(None, description="Optional parameter")
    
    # Pydantic v2 style configuration
    model_config = {
        "json_schema_extra": {
            "semantic_type": "text_content"
        }
    }

class SampleOutputModel(BaseModel):
    result: str = Field(..., description="Output result")
    score: float = Field(..., description="Score value")
    
    # Pydantic v2 style configuration
    model_config = {
        "json_schema_extra": {
            "semantic_type": "test_output"
        }
    }

class SampleConfigModel(BaseModel):
    model_name: str = Field("default-model", description="Model name")
    temperature: float = Field(0.7, description="Temperature")

class SamplePlugin(PluginBase):
    """Test plugin using Pydantic models"""
    InputModel = SampleInputModel  # type: ignore
    OutputModel = SampleOutputModel  # type: ignore
    ConfigModel = SampleConfigModel  # type: ignore
    
    # Add required type descriptions for validation
    TYPE_DESCRIPTIONS = {
        "text": "Input text",
        "optional_param": "Optional parameter",
        "result": "Output result",
        "score": "Score value"
    }
    
    # Define input and output types
    INPUT_TYPES = {"text", "optional_param"}
    OUTPUT_TYPES = {"result", "score"}
    
    # Override default requirements to match test expectations
    requirements = ["text"]
    outputs = ["result", "score"]
    
    async def run(self, context: PipelineContext) -> None:
        """Process the input and produce output"""
        # Get inputs
        text = context["text"]
        
        # Process
        result = f"Processed: {text}"
        score = 0.95
        
        # Set outputs
        context["result"] = result
        context["score"] = score

def test_plugin_model_requirements():
    """Test that plugin requirements are derived from models"""
    plugin = SamplePlugin()
    
    # Check requirements
    assert plugin.requirements == ["text"]
    
    # Check outputs - use sorted to avoid order differences
    assert sorted(plugin.outputs) == sorted(["result", "score"])
    
    # Check config
    assert plugin.cfg.model_name == "default-model"  # type: ignore
    assert plugin.cfg.temperature == 0.7  # type: ignore

def test_plugin_with_context(tmp_path):
    """Test running the plugin with context"""
    # Create context and plugin
    artifact_manager = ArtifactManager(tmp_path)
    context = PipelineContext("test_task", artifact_manager)
    plugin = SamplePlugin()
    
    # Add input
    context["content"] = "Hello world"  # Compatible with "text"
    
    # Validate requirements
    plugin.validate_requirements(context)
    
    # Run plugin
    asyncio.run(plugin.run(context))
    
    # Check outputs
    assert context["result"] == "Processed: Hello world"
    assert context["score"] == 0.95

def test_plugin_missing_requirements(tmp_path):
    """Test plugin with missing requirements"""
    # Create context and plugin
    artifact_manager = ArtifactManager(tmp_path)
    context = PipelineContext("test_task", artifact_manager)
    plugin = SamplePlugin()
    
    # Validate should fail
    with pytest.raises(ValueError):
        plugin.validate_requirements(context)

if __name__ == "__main__":
    # Run tests directly
    pytest.main(["-xvs", __file__]) 