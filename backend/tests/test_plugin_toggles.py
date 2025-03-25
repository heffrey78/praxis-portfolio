import pytest
import tempfile
from unittest.mock import AsyncMock, patch
from src.core.dependency_container import DependencyContainer
from src.core.context import PipelineContext
from src.core.pipeline_definition import PipelineDefinition, StepConfig, ParamDefinition
from src.core.orchestrator import PipelineOrchestrator
from src.plugins.plugin_base import PluginBase
from src.plugins.toggle_plugin import TogglePluginMixin

@pytest.fixture
def dependency_container():
    with tempfile.TemporaryDirectory() as temp_dir:
        container = DependencyContainer({
            'artifacts_dir': temp_dir
        })
        yield container

class MockContentQAPlugin(TogglePluginMixin):
    """Mock QA plugin that respects the qaGeneration toggle."""
    TOGGLE_NAME = "qaGeneration"
    requirements = ["transcript"]
    outputs = ["qa_pairs"]
    INPUT_TYPES = {"transcript"}
    OUTPUT_TYPES = {"qa_pairs"}
    TYPE_DESCRIPTIONS = {
        "transcript": "Input transcript text",
        "qa_pairs": "Generated question-answer pairs"
    }

    async def _run_enabled(self, context: PipelineContext) -> None:
        """Run the plugin when enabled."""
        context["qa_pairs"] = [
            {"question": "Test Q1?", "answer": "Test A1"},
            {"question": "Test Q2?", "answer": "Test A2"}
        ]
    
    def _get_disabled_value(self) -> list:
        """Return empty list when disabled."""
        return []

class MockSummaryPlugin(TogglePluginMixin):
    """Mock summary plugin that respects the contentSummary toggle."""
    TOGGLE_NAME = "contentSummary"
    requirements = ["transcript"]
    outputs = ["summary"]
    INPUT_TYPES = {"transcript"}
    OUTPUT_TYPES = {"summary"}
    TYPE_DESCRIPTIONS = {
        "transcript": "Input transcript text",
        "summary": "Generated summary"
    }

    async def _run_enabled(self, context: PipelineContext) -> None:
        """Run the plugin when enabled."""
        context["summary"] = "This is a test summary"
    
    def _get_disabled_value(self) -> str:
        """Return empty string when disabled."""
        return ""

@pytest.mark.asyncio
async def test_plugin_toggles(dependency_container):
    """Test that plugins respect their toggle flags."""
    registry = dependency_container.get_step_registry()
    
    # Register mock plugins
    registry.register_or_override_plugin("content_qa", MockContentQAPlugin)
    registry.register_or_override_plugin("content_summary", MockSummaryPlugin)
    
    # Define pipeline
    pipeline_def = PipelineDefinition(
        id="test_pipeline",
        name="Test Pipeline",
        description="Pipeline for testing plugin toggles",
        params=[
            ParamDefinition(
                name="qaGeneration",
                required=False,
                description="Whether to generate Q&A pairs",
                type="boolean"
            ),
            ParamDefinition(
                name="contentSummary",
                required=False,
                description="Whether to generate content summary",
                type="boolean"
            )
        ],
        steps=[
            StepConfig(
                name="summarize",
                plugin="content_summary",
                depends_on=[]
            ),
            StepConfig(
                name="qa",
                plugin="content_qa",
                depends_on=["summarize"]
            )
        ]
    )
    
    # Register pipeline
    pipeline_registry = dependency_container.get_pipeline_registry()
    pipeline_registry.register(pipeline_def)
    
    # Create orchestrator
    orchestrator = PipelineOrchestrator(dependency_container)
    
    # Test Case 1: All features enabled (default)
    context1 = PipelineContext(
        task_id="test_task_1",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    context1["transcript"] = "Test transcript"
    
    # Execute plugins directly since we're testing their toggle behavior
    summary_plugin = MockSummaryPlugin()
    qa_plugin = MockContentQAPlugin()
    
    await summary_plugin.run(context1)
    await qa_plugin.run(context1)
    
    assert "summary" in context1
    assert context1["summary"] == "This is a test summary"
    assert "qa_pairs" in context1
    assert len(context1["qa_pairs"]) == 2
    
    # Test Case 2: QA disabled
    context2 = PipelineContext(
        task_id="test_task_2",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    context2["transcript"] = "Test transcript"
    context2["qaGeneration"] = False
    
    await summary_plugin.run(context2)
    await qa_plugin.run(context2)
    
    assert "summary" in context2
    assert context2["summary"] == "This is a test summary"
    assert "qa_pairs" in context2
    assert len(context2["qa_pairs"]) == 0  # Empty list when disabled
    
    # Test Case 3: Summary disabled
    context3 = PipelineContext(
        task_id="test_task_3",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    context3["transcript"] = "Test transcript"
    context3["contentSummary"] = False
    
    await summary_plugin.run(context3)
    await qa_plugin.run(context3)
    
    assert "summary" in context3
    assert context3["summary"] == ""  # Empty string when disabled
    assert "qa_pairs" in context3
    assert len(context3["qa_pairs"]) == 2
    
    # Test Case 4: Both disabled
    context4 = PipelineContext(
        task_id="test_task_4",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    context4["transcript"] = "Test transcript"
    context4["qaGeneration"] = False
    context4["contentSummary"] = False
    
    await summary_plugin.run(context4)
    await qa_plugin.run(context4)
    
    assert "summary" in context4
    assert context4["summary"] == ""  # Empty string when disabled
    assert "qa_pairs" in context4
    assert len(context4["qa_pairs"]) == 0  # Empty list when disabled

@pytest.mark.asyncio
async def test_plugin_toggle_validation(dependency_container):
    """Test validation of toggle parameters."""
    registry = dependency_container.get_step_registry()
    
    # Register mock plugins
    registry.register_or_override_plugin("content_qa", MockContentQAPlugin)
    registry.register_or_override_plugin("content_summary", MockSummaryPlugin)
    
    # Create a simple pipeline for testing
    pipeline_def = PipelineDefinition(
        id="validation_test_pipeline",
        name="Validation Test Pipeline",
        description="Pipeline for testing toggle validation",
        params=[
            ParamDefinition(
                name="qaGeneration",
                required=False,
                description="Whether to generate Q&A pairs",
                type="boolean"
            )
        ],
        steps=[
            StepConfig(
                name="qa",
                plugin="content_qa",
                depends_on=[]
            )
        ]
    )
    
    # Register pipeline
    pipeline_registry = dependency_container.get_pipeline_registry()
    pipeline_registry.register(pipeline_def)
    
    # Create orchestrator
    orchestrator = PipelineOrchestrator(dependency_container)
    
    # Test invalid toggle value
    context = PipelineContext(
        task_id="validation_test",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    context["transcript"] = "Test transcript"
    context["qaGeneration"] = "invalid"  # Should be boolean
    
    # Should raise ValueError due to invalid parameter type
    with pytest.raises(ValueError) as exc_info:
        await orchestrator.run_pipeline(pipeline_def.id, context)
    assert "Invalid parameter types" in str(exc_info.value)
    assert "qaGeneration (expected boolean)" in str(exc_info.value)

@pytest.mark.asyncio
async def test_missing_toggle_name():
    """Test that plugins must define TOGGLE_NAME."""
    
    class InvalidPlugin(TogglePluginMixin):
        requirements = ["test"]
        outputs = ["test"]
        INPUT_TYPES = {"test"}
        OUTPUT_TYPES = {"test"}
        TYPE_DESCRIPTIONS = {
            "test": "Test input/output type"
        }
        
        async def _run_enabled(self, context):
            pass
            
        def _get_disabled_value(self):
            return None
    
    plugin = InvalidPlugin()
    context = PipelineContext(task_id="test", artifact_manager=None)
    
    with pytest.raises(NotImplementedError, match="must define TOGGLE_NAME"):
        plugin.get_toggle_state(context) 