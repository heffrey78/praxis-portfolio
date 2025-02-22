import pytest
import tempfile
from unittest.mock import AsyncMock, patch
from src.core.dependency_container import DependencyContainer
from src.core.context import PraxisContext
from src.core.pipeline_definition import PipelineDefinition, StepConfig, ParamDefinition
from src.core.orchestrator import PipelineOrchestrator
from src.plugins.plugin_base import PluginBase

@pytest.fixture
def dependency_container():
    with tempfile.TemporaryDirectory() as temp_dir:
        container = DependencyContainer({
            'artifacts_dir': temp_dir
        })
        yield container

class MockContentQAPlugin(PluginBase):
    """Mock QA plugin that respects the qaGeneration toggle."""
    requirements = ["transcript"]
    outputs = ["qa_pairs"]
    INPUT_TYPES = {"transcript"}
    OUTPUT_TYPES = {"qa_pairs"}
    TYPE_DESCRIPTIONS = {
        "transcript": "Input transcript text",
        "qa_pairs": "Generated question-answer pairs"
    }

    async def run(self, context: PraxisContext) -> None:
        self.validate_requirements(context)
        
        # Check if QA generation is enabled
        if not context.get("qaGeneration", True):  # Default to True if not specified
            context["qa_pairs"] = []  # Empty list indicates no QA was generated
            return
            
        # Mock QA generation
        context["qa_pairs"] = [
            {"question": "Test Q1?", "answer": "Test A1"},
            {"question": "Test Q2?", "answer": "Test A2"}
        ]

class MockSummaryPlugin(PluginBase):
    """Mock summary plugin that respects the contentSummary toggle."""
    requirements = ["transcript"]
    outputs = ["summary"]
    INPUT_TYPES = {"transcript"}
    OUTPUT_TYPES = {"summary"}
    TYPE_DESCRIPTIONS = {
        "transcript": "Input transcript text",
        "summary": "Generated summary"
    }

    async def run(self, context: PraxisContext) -> None:
        self.validate_requirements(context)
        
        # Check if summary generation is enabled
        if not context.get("contentSummary", True):  # Default to True if not specified
            context["summary"] = ""  # Empty string indicates no summary was generated
            return
            
        # Mock summary generation
        context["summary"] = "This is a test summary"

@pytest.mark.asyncio
async def test_plugin_toggles(dependency_container):
    """Test that plugins respect their toggle flags."""
    # Mock the orchestrator's run method to ensure we capture the actual plugin execution
    mock_run_step = AsyncMock()
    
    with patch("src.core.orchestrator.PipelineOrchestrator._run_step", side_effect=mock_run_step) as mock:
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
        context1 = PraxisContext(
            task_id="test_task_1",
            artifact_manager=dependency_container.get_artifact_manager()
        )
        context1["transcript"] = "Test transcript"
        await orchestrator.run_pipeline(pipeline_def.id, context1)
        
        assert "summary" in context1
        assert context1["summary"] == "This is a test summary"
        assert "qa_pairs" in context1
        assert len(context1["qa_pairs"]) == 2
        
        # Verify both plugins were called
        assert mock.call_count >= 2
        
        # Test Case 2: QA disabled
        context2 = PraxisContext(
            task_id="test_task_2",
            artifact_manager=dependency_container.get_artifact_manager()
        )
        context2["transcript"] = "Test transcript"
        context2["qaGeneration"] = False
        await orchestrator.run_pipeline(pipeline_def.id, context2)
        
        assert "summary" in context2
        assert context2["summary"] == "This is a test summary"
        assert "qa_pairs" in context2
        assert len(context2["qa_pairs"]) == 0  # Empty list when disabled
        
        # Test Case 3: Summary disabled
        context3 = PraxisContext(
            task_id="test_task_3",
            artifact_manager=dependency_container.get_artifact_manager()
        )
        context3["transcript"] = "Test transcript"
        context3["contentSummary"] = False
        await orchestrator.run_pipeline(pipeline_def.id, context3)
        
        assert "summary" in context3
        assert context3["summary"] == ""  # Empty string when disabled
        assert "qa_pairs" in context3
        assert len(context3["qa_pairs"]) == 2
        
        # Test Case 4: Both disabled
        context4 = PraxisContext(
            task_id="test_task_4",
            artifact_manager=dependency_container.get_artifact_manager()
        )
        context4["transcript"] = "Test transcript"
        context4["qaGeneration"] = False
        context4["contentSummary"] = False
        await orchestrator.run_pipeline(pipeline_def.id, context4)
        
        assert "summary" in context4
        assert context4["summary"] == ""  # Empty string when disabled
        assert "qa_pairs" in context4
        assert len(context4["qa_pairs"]) == 0  # Empty list when disabled

@pytest.mark.asyncio
async def test_plugin_toggle_error_handling(dependency_container):
    """Test error handling for plugin toggles."""
    registry = dependency_container.get_step_registry()
    
    # Register mock plugins
    registry.register_or_override_plugin("content_qa", MockContentQAPlugin)
    registry.register_or_override_plugin("content_summary", MockSummaryPlugin)
    
    # Create a simple pipeline for testing
    pipeline_def = PipelineDefinition(
        id="error_test_pipeline",
        name="Error Test Pipeline",
        description="Pipeline for testing toggle error handling",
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
    context = PraxisContext(
        task_id="error_test",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    context["transcript"] = "Test transcript"
    context["qaGeneration"] = "invalid"  # Should be boolean
    
    # Should still run without error, treating non-boolean as False
    await orchestrator.run_pipeline(pipeline_def.id, context)
    assert "qa_pairs" in context
    assert len(context["qa_pairs"]) == 0  # Treated as disabled 