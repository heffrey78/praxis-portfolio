from typing import Dict, Any
import pytest
from src.core.context import PipelineContext
from src.core.dag_executor import DAGExecutor
from src.plugins.source.video_download import VideoDownloadPlugin
from src.plugins.transform.audio_extract import AudioExtractPlugin
from src.core.step_config import StepConfig
from src.plugins.plugin_base import PluginBase
from src.core.dependency_container import DependencyContainer
import asyncio
import logging

logger = logging.getLogger(__name__)

@pytest.fixture
def dependency_container(tmp_path):
    """Provides a DependencyContainer for tests in this module."""
    # Use tmp_path provided by pytest for a unique temp dir per test
    container = DependencyContainer({
        'artifacts_dir': str(tmp_path)
    })
    return container

class MockVideoDownloadPlugin(VideoDownloadPlugin):
    def __init__(self):
        super().__init__(mock_mode=True)

class MockAudioExtractPlugin(AudioExtractPlugin):
    def __init__(self):
        super().__init__(mock_mode=True)

@pytest.mark.asyncio
async def test_dag_executor_single_step(dependency_container, caplog):
    # Set log level for this test
    caplog.set_level(logging.INFO)
    
    registry = dependency_container.get_step_registry()
    
    class TestPlugin(PluginBase):
        requirements = []
        
        async def run(self, context):
            logger.info(f"[Mock TestPlugin] Running. Modifying context[{id(context)}].")
            context["test"] = "done"
            logger.info(f"[Mock TestPlugin] Context modified: {context._data}")
            
    registry.register_plugin("test", TestPlugin)
    
    context = PipelineContext(task_id="test_task", artifact_manager=dependency_container.get_artifact_manager())
    logger.info(f"[Test Setup] Context ID before executeDAG: {id(context)}")
    executor = DAGExecutor(dependency_container)
    
    steps = [
        StepConfig(name="test_step", plugin="test", depends_on=[])
    ]
    
    await executor.executeDAG(context, steps)
    logger.info(f"[Test Assert] Context ID after executeDAG: {id(context)}")
    logger.info(f"[Test Assert] Context data before assert: {context._data}")
    # Add a log capturing the state right before assertion
    log_output_before_assert = caplog.text
    try:
        assert context["test"] == "done"
    except KeyError as e:
        logger.error(f"Assertion failed! Context data: {context._data}")
        logger.error(f"Full logs before assert:\n{log_output_before_assert}")
        raise e

@pytest.mark.asyncio
async def test_dag_executor_multi_step(dependency_container):
    registry = dependency_container.get_step_registry()
    
    class Step1Plugin(PluginBase):
        requirements = []
        outputs = ["step1"]
        TYPE_DESCRIPTIONS = {"step1": "Step 1 output"}
        
        async def run(self, context):
            context["step1"] = "done"
            
    class Step2Plugin(PluginBase):
        requirements = ["step1"]
        outputs = ["step2"]
        TYPE_DESCRIPTIONS = {"step2": "Step 2 output"}
        
        async def run(self, context):
            assert isinstance(context["step1"], dict)
            assert context["step1"]["step1"] == "done"
            context["step2"] = "done"
            
    registry.register_plugin("step1", Step1Plugin)
    registry.register_plugin("step2", Step2Plugin)
    
    context = PipelineContext(task_id="test_task", artifact_manager=dependency_container.get_artifact_manager())
    executor = DAGExecutor(dependency_container)
    
    steps = [
        StepConfig(name="step1", plugin="step1", depends_on=[]),
        StepConfig(name="step2", plugin="step2", depends_on=["step1"])
    ]
    
    await executor.executeDAG(context, steps)
    assert context["step1"]["step1"] == "done"
    assert context["step2"]["step2"] == "done"

@pytest.mark.asyncio
async def test_dag_executor_cycle_detection(cleanup_tasks):
    container = DependencyContainer()
    registry = container.get_step_registry()
    
    class TestPlugin(PluginBase):
        requirements = []
        outputs = ["output"]
        TYPE_DESCRIPTIONS = {"output": "Test output"}
        
        async def run(self, context):
            pass
            
    registry.register_plugin("test", TestPlugin)
    
    context = PipelineContext(task_id="test_task", artifact_manager=container.get_artifact_manager())
    executor = DAGExecutor(container)
    
    steps = [
        StepConfig(name="step1", plugin="test", depends_on=["step2"]),
        StepConfig(name="step2", plugin="test", depends_on=["step1"])
    ]
    
    with pytest.raises(ValueError, match="Pipeline contains circular dependencies"):
        await executor.executeDAG(context, steps)

@pytest.mark.asyncio
async def test_dag_executor_parallel_steps(cleanup_tasks):
    container = DependencyContainer()
    registry = container.get_step_registry()
    
    class TestPlugin(PluginBase):
        requirements = []
        outputs = []
        TYPE_DESCRIPTIONS = {}
        
        async def run(self, context):
            context[f"step_{id(self)}"] = "done"
            
    registry.register_plugin("test", TestPlugin)
    
    context = PipelineContext(task_id="test_task", artifact_manager=container.get_artifact_manager())
    executor = DAGExecutor(container)
    
    steps = [
        StepConfig(name="step1", plugin="test", depends_on=[]),
        StepConfig(name="step2", plugin="test", depends_on=[])
    ]
    
    await executor.executeDAG(context, steps)
    
    # Count completed steps in context
    completed_steps = len([k for k in context._data if k.startswith("step_")])
    assert completed_steps == 2