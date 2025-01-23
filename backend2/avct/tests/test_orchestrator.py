import os
import pytest
from ..orchestrator import PipelineOrchestrator
from ..step_registry import StepRegistry
from ..context import AVCTContext
from ..plugins.video_download import VideoDownloadPlugin
from ..pipeline_definition import PipelineDefinition
from ..step_config import StepConfig
from ..dependency_container import DependencyContainer
import tempfile
from pathlib import Path
from ..plugins.plugin_base import PluginBase

class MockVideoDownloadPlugin(VideoDownloadPlugin):
    def __init__(self):
        super().__init__(mock_mode=True)

@pytest.fixture
def dependency_container():
    with tempfile.TemporaryDirectory() as temp_dir:
        container = DependencyContainer({
            'artifacts_dir': temp_dir
        })
        yield container

@pytest.mark.asyncio
async def test_orchestrator_single_step(dependency_container):
    registry = dependency_container.get_step_registry()
    
    class TestPlugin(PluginBase):
        async def run(self, context):
            context["test"] = "done"
            
    registry.register_plugin("test", TestPlugin)
    
    orchestrator = PipelineOrchestrator(dependency_container)
    context = AVCTContext(task_id="test_task", artifacts_dir=dependency_container._config['artifacts_dir'])
    
    pipeline_def = {
        "id": "test_pipeline",
        "name": "Test Pipeline",
        "description": "A test pipeline",
        "steps": {
            "step1": {
                "plugin": "test",
                "depends_on": []
            }
        }
    }
    
    await orchestrator.runPipeline(context, pipeline_def)
    assert context["test"] == "done"

@pytest.mark.asyncio
async def test_orchestrator_invalid_pipeline(dependency_container):
    orchestrator = PipelineOrchestrator(dependency_container)
    registry = dependency_container.get_step_registry()
    
    # Register test plugin first
    class TestPlugin(PluginBase):
        async def run(self, context):
            pass
    registry.register_plugin("test", TestPlugin)
    
    context = AVCTContext(task_id="test_task", artifacts_dir=dependency_container._config['artifacts_dir'])
    
    invalid_pipeline = {
        "id": "invalid",
        "name": "Invalid Pipeline",
        "description": "An invalid pipeline",
        "steps": {
            "step1": {
                "plugin": "test",
                "depends_on": ["nonexistent"]
            }
        }
    }
    
    with pytest.raises(ValueError) as exc_info:
        await orchestrator.runPipeline(context, invalid_pipeline)
    assert "unable to complete pipeline" in str(exc_info.value).lower()

@pytest.mark.asyncio
async def test_orchestrator_missing_plugin(dependency_container):
    orchestrator = PipelineOrchestrator(dependency_container)
    context = AVCTContext(task_id="test_task", artifacts_dir=dependency_container._config['artifacts_dir'])
    
    pipeline_def = {
        "id": "test_pipeline",
        "name": "Test Pipeline",
        "description": "A test pipeline",
        "steps": {
            "step1": {
                "plugin": "nonexistent",
                "depends_on": []
            }
        }
    }
    
    with pytest.raises(ValueError) as exc_info:
        await orchestrator.runPipeline(context, pipeline_def)
    assert "unknown plugin" in str(exc_info.value).lower() 