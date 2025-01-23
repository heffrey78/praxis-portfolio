import pytest
from ..dag_executor import DAGExecutor
from ..step_registry import StepRegistry
from ..context import AVCTContext
from ..plugins.video_download import VideoDownloadPlugin
from ..plugins.audio_extract import AudioExtractPlugin
from ..step_config import StepConfig
import tempfile
from pathlib import Path
from ..plugins.plugin_base import PluginBase
from ..dependency_container import DependencyContainer

class MockVideoDownloadPlugin(VideoDownloadPlugin):
    def __init__(self):
        super().__init__(mock_mode=True)

class MockAudioExtractPlugin(AudioExtractPlugin):
    def __init__(self):
        super().__init__(mock_mode=True)

@pytest.mark.asyncio
async def test_dag_executor_single_step():
    container = DependencyContainer()
    registry = StepRegistry(container)
    
    class TestPlugin(PluginBase):
        async def run(self, context):
            context["test"] = "done"
            
    registry.register_plugin("test", TestPlugin)
    
    with tempfile.TemporaryDirectory() as temp_dir:
        context = AVCTContext(task_id="test_task", artifacts_dir=temp_dir)
        executor = DAGExecutor(registry)
        
        steps = {
            "step1": {
                "plugin": "test",
                "dependencies": []
            }
        }
        
        await executor.executeDAG(context, steps)
        assert context["test"] == "done"

@pytest.mark.asyncio
async def test_dag_executor_multi_step():
    container = DependencyContainer()
    registry = StepRegistry(container)
    
    class Step1Plugin(PluginBase):
        async def run(self, context):
            context["step1"] = "done"
            
    class Step2Plugin(PluginBase):
        async def run(self, context):
            assert context["step1"] == "done"
            context["step2"] = "done"
            
    registry.register_plugin("step1", Step1Plugin)
    registry.register_plugin("step2", Step2Plugin)
    
    with tempfile.TemporaryDirectory() as temp_dir:
        context = AVCTContext(task_id="test_task", artifacts_dir=temp_dir)
        executor = DAGExecutor(registry)
        
        steps = {
            "step1": {
                "plugin": "step1",
                "dependencies": []
            },
            "step2": {
                "plugin": "step2",
                "dependencies": ["step1"]
            }
        }
        
        await executor.executeDAG(context, steps)
        assert context["step1"] == "done"
        assert context["step2"] == "done"

@pytest.mark.asyncio
async def test_dag_executor_cycle_detection():
    container = DependencyContainer()
    registry = StepRegistry(container)
    
    class TestPlugin(PluginBase):
        async def run(self, context):
            pass
            
    registry.register_plugin("test", TestPlugin)
    
    with tempfile.TemporaryDirectory() as temp_dir:
        context = AVCTContext(task_id="test_task", artifacts_dir=temp_dir)
        executor = DAGExecutor(registry)
        
        steps = {
            "step1": {
                "plugin": "test",
                "depends_on": ["step2"]
            },
            "step2": {
                "plugin": "test",
                "depends_on": ["step1"]
            }
        }
        
        with pytest.raises(ValueError) as exc_info:
            await executor.executeDAG(context, steps)
        assert "circular dependencies" in str(exc_info.value).lower()

@pytest.mark.asyncio
async def test_dag_executor_parallel_steps():
    container = DependencyContainer()
    registry = StepRegistry(container)
    
    class TestPlugin(PluginBase):
        async def run(self, context):
            context[f"step_{id(self)}"] = "done"
            
    registry.register_plugin("test", TestPlugin)
    
    with tempfile.TemporaryDirectory() as temp_dir:
        context = AVCTContext(task_id="test_task", artifacts_dir=temp_dir)
        executor = DAGExecutor(registry)
        
        steps = {
            "step1": {
                "plugin": "test",
                "depends_on": []
            },
            "step2": {
                "plugin": "test",
                "depends_on": []
            }
        }
        
        await executor.executeDAG(context, steps)
        
        # Count completed steps in context
        completed_steps = len([k for k in context._data if k.startswith("step_")])
        assert completed_steps == 2 