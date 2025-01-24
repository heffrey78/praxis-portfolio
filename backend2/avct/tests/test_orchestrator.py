import os
import pytest
import asyncio
from typing import Dict, Any
from ..orchestrator import PipelineOrchestrator
from ..step_registry import StepRegistry
from ..context import AVCTContext
from ..plugins.source.video_download import VideoDownloadPlugin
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
    context = AVCTContext(
        task_id="test_task",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    
    pipeline_def = PipelineDefinition(
        id="test_pipeline",
        name="Test Pipeline",
        description="A simple test pipeline",
        params=[],
        steps=[
            StepConfig(
                name="step1",
                plugin="test",
                depends_on=[],
                critical=True
            )
        ]
    )
    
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
    
    context = AVCTContext(
        task_id="test_task",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    
    invalid_pipeline = PipelineDefinition(
        id="invalid",
        name="Invalid Pipeline",
        description="A pipeline with invalid dependencies",
        params=[],
        steps=[
            StepConfig(
                name="step1",
                plugin="test",
                depends_on=["nonexistent"],
                critical=True
            )
        ]
    )
    
    with pytest.raises(ValueError) as exc_info:
        await orchestrator.runPipeline(context, invalid_pipeline)
    assert "unknown step" in str(exc_info.value).lower()

@pytest.mark.asyncio
async def test_orchestrator_missing_plugin(dependency_container):
    orchestrator = PipelineOrchestrator(dependency_container)
    context = AVCTContext(
        task_id="test_task",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    
    pipeline_def = PipelineDefinition(
        id="test_pipeline",
        name="Test Pipeline",
        description="A pipeline with a nonexistent plugin",
        params=[],
        steps=[
            StepConfig(
                name="step1",
                plugin="nonexistent",
                depends_on=[],
                critical=True
            )
        ]
    )
    
    with pytest.raises(ValueError) as exc_info:
        await orchestrator.runPipeline(context, pipeline_def)
    assert "unknown plugin" in str(exc_info.value).lower()

@pytest.mark.asyncio
async def test_orchestrator_max_workers(dependency_container):
    registry = dependency_container.get_step_registry()
    
    class TestPlugin(PluginBase):
        async def run(self, context):
            context["test"] = "done"
            
    registry.register_plugin("test", TestPlugin)
    
    # Create orchestrator with custom max_workers
    orchestrator = PipelineOrchestrator(dependency_container, max_workers=2)
    assert orchestrator._dag_executor.max_workers == 2
    
    # Create pipeline with parallel steps
    pipeline_def = PipelineDefinition(
        id="test_pipeline",
        name="Test Pipeline",
        description="A pipeline with parallel steps",
        params=[],
        steps=[
            StepConfig(name="step1", plugin="test", depends_on=[], critical=True),
            StepConfig(name="step2", plugin="test", depends_on=[], critical=True),
            StepConfig(name="step3", plugin="test", depends_on=[], critical=True)
        ]
    )
    
    # Run pipeline and verify it completes
    context = AVCTContext(
        task_id="test_task",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    await orchestrator.runPipeline(context, pipeline_def)
    assert context["test"] == "done" 