import pytest
import os
import tempfile
from pathlib import Path
from src.core.orchestrator import PipelineOrchestrator
from src.core.context import PipelineContext
from src.core.dependency_container import DependencyContainer
from src.plugins.plugin_base import PluginBase
from src.core.pipeline_definition import PipelineDefinition, StepConfig, ParamDefinition

class MockLoadTranscriptPlugin(PluginBase):
    INPUT_TYPES = {"file_path"}
    OUTPUT_TYPES = {"transcript"}
    TYPE_DESCRIPTIONS = {
        "file_path": "Path to transcript file",
        "transcript": "Full text transcript"
    }
    
    async def run(self, context):
        self.context = context
        
        # Support both file_path and transcript_path parameters
        file_path = context.get("file_path") or context.get("transcript_path")
        if not file_path:
            raise ValueError("Missing required input: either file_path or transcript_path must be provided")
            
        mock_transcript = """[00:00:00.000000] This is a mock transcript for testing purposes.
[00:00:05.000000] It contains multiple lines to simulate a real transcript.
[00:00:10.000000] Each line has a timestamp to match real transcript format."""
        
        # Save transcript to file
        transcript_path = str(Path(context.artifacts_dir) / "text" / "transcript.txt")
        os.makedirs(os.path.dirname(transcript_path), exist_ok=True)
        with open(transcript_path, "w") as f:
            f.write(mock_transcript)
            
        context["transcript"] = mock_transcript
        context["transcript_path"] = transcript_path

class MockSummarizerPlugin(PluginBase):
    INPUT_TYPES = {"transcript"}
    OUTPUT_TYPES = {"summary", "key_points", "themes"}
    TYPE_DESCRIPTIONS = {
        "transcript": "Transcript text to summarize",
        "summary": "Generated summary",
        "key_points": "Key points from the content",
        "themes": "Main themes identified"
    }
    
    async def create_mock_summary(self) -> tuple[str, list, list]:
        return (
            "Mock summary",
            ["Mock point 1", "Mock point 2"],
            [{"title": "Mock theme", "description": "Mock description"}]
        )
    
    async def run(self, context):
        self.context = context
        summary, key_points, themes = await self.create_mock_summary()
        context["summary"] = summary
        context["key_points"] = key_points
        context["themes"] = themes

class MockOverviewPlugin(PluginBase):
    INPUT_TYPES = {"transcript"}
    OUTPUT_TYPES = {"overview", "key_questions"}
    TYPE_DESCRIPTIONS = {
        "transcript": "Transcript text to create overview from",
        "overview": "Generated overview",
        "key_questions": "Key questions about the content"
    }
    
    async def create_mock_overview(self) -> tuple[str, list]:
        return ("Mock overview", ["Mock question 1", "Mock question 2"])
    
    async def run(self, context):
        self.context = context
        overview, key_questions = await self.create_mock_overview()
        context["overview"] = overview
        context["key_questions"] = key_questions

class MockChapterDetectPlugin(PluginBase):
    INPUT_TYPES = {"transcript"}
    OUTPUT_TYPES = {"chapters"}
    TYPE_DESCRIPTIONS = {
        "transcript": "Transcript text to detect chapters in",
        "chapters": "Detected chapters with summaries"
    }
    
    async def create_mock_chapters(self) -> list:
        return [{
            "title": "Mock chapter 1",
            "start": 0,
            "end": 10,
            "summary": "Mock chapter summary"
        }]
    
    async def run(self, context):
        self.context = context
        context["chapters"] = await self.create_mock_chapters()

class MockContentQAPlugin(PluginBase):
    INPUT_TYPES = {"chapters"}
    OUTPUT_TYPES = {"qa_pairs"}
    TYPE_DESCRIPTIONS = {
        "chapters": "Chapter content to generate QA from",
        "qa_pairs": "Generated question-answer pairs"
    }
    
    async def create_mock_qa(self) -> list:
        return [{
            "question": "Mock question",
            "answer": "Mock answer",
            "type": "multiple_choice",
            "options": ["A", "B", "C"]
        }]
    
    async def run(self, context):
        self.context = context
        context["qa_pairs"] = await self.create_mock_qa()

@pytest.fixture
def dependency_container():
    with tempfile.TemporaryDirectory() as temp_dir:
        container = DependencyContainer({
            'artifacts_dir': temp_dir
        })
        yield container

@pytest.mark.asyncio
async def test_transcript_analysis_pipeline(dependency_container):
    registry = dependency_container.get_step_registry()
    
    # Register mock plugins
    registry.register_or_override_plugin("load_transcript", MockLoadTranscriptPlugin)
    registry.register_or_override_plugin("content_summarize", MockSummarizerPlugin)
    registry.register_or_override_plugin("content_overview", MockOverviewPlugin)
    registry.register_or_override_plugin("chapter_detect", MockChapterDetectPlugin)
    registry.register_or_override_plugin("content_qa", MockContentQAPlugin)
    
    # Create orchestrator
    orchestrator = PipelineOrchestrator(dependency_container)
    
    # Create context with required input
    context = PipelineContext(
        task_id="test_task",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    context["transcript_path"] = str(Path(context.artifacts_dir) / "input_transcript.txt")
    
    # Define pipeline
    pipeline_def = PipelineDefinition(
        id="transcript_full_analysis",
        name="Transcript Analysis Pipeline",
        description="Pipeline for testing transcript analysis",
        params=[
            ParamDefinition(
                name="transcript_path",
                required=True,
                description="Path to the transcript file to analyze",
                type="string"
            )
        ],
        steps=[
            StepConfig(
                name="load_transcript",
                plugin="load_transcript",
                depends_on=[]
            ),
            StepConfig(
                name="summarize",
                plugin="content_summarize",
                depends_on=["load_transcript"]
            ),
            StepConfig(
                name="overview",
                plugin="content_overview",
                depends_on=["load_transcript"]
            ),
            StepConfig(
                name="chapter_detect",
                plugin="chapter_detect",
                depends_on=["load_transcript"]
            ),
            StepConfig(
                name="qa",
                plugin="content_qa",
                depends_on=["chapter_detect"]
            )
        ]
    )
    
    # Register the pipeline and plugins
    registry = dependency_container.get_pipeline_registry()
    registry.register(pipeline_def)
    
    # Run pipeline
    await orchestrator.runPipeline(context, pipeline_def)
    
    # Verify outputs
    assert "transcript" in context
    assert "transcript_path" in context
    assert "summary" in context
    assert "key_points" in context
    assert "themes" in context
    assert "overview" in context
    assert "key_questions" in context
    assert "chapters" in context
    assert "qa_pairs" in context

    # Verify artifact files were created
    artifacts_dir = Path(context.artifacts_dir)
    assert (artifacts_dir / "text" / "transcript.txt").exists()

def verify_context_types(plugin: PluginBase, context: PipelineContext) -> None:
    """Verify that all context values match expected types for the plugin."""
    # Get plugin's type hints from docstring or annotations
    for key in plugin.outputs:
        assert key in context, f"Required output {key} not found in context"
        value = context[key]
        # Basic type checks - extend based on your type system
        if key == "transcript":
            assert isinstance(value, str), f"Context key '{key}' should be str, got {type(value)}"
        elif key == "summary":
            assert isinstance(value, (str, dict)), f"Context key '{key}' should be str or dict, got {type(value)}"
        # Add more type checks as needed

@pytest.mark.asyncio
async def test_load_transcript_context_types():
    """Test that LoadTranscriptPlugin sets correct context value types."""
    # Setup
    with tempfile.TemporaryDirectory() as temp_dir:
        container = DependencyContainer({"artifacts_dir": temp_dir})
        artifact_manager = container.get_artifact_manager()
        context = PipelineContext(
            task_id="test_task",
            artifact_manager=artifact_manager
        )
        plugin = MockLoadTranscriptPlugin()
        
        # Create a test transcript file
        test_transcript = "Test transcript content"
        transcript_path = os.path.join(temp_dir, "input.txt")
        with open(transcript_path, "w") as f:
            f.write(test_transcript)
        
        context["transcript_path"] = transcript_path
        
        # Run plugin
        await plugin.run(context)
        
        # Verify context types
        verify_context_types(plugin, context)
        
        # Specific checks for LoadTranscriptPlugin
        assert isinstance(context["transcript"], str), "transcript should be a string"
        assert isinstance(context["transcript_path"], str), "transcript_path should be a string"

@pytest.mark.asyncio
async def test_pipeline_context_types():
    """Test that full pipeline maintains correct context types throughout execution."""
    with tempfile.TemporaryDirectory() as temp_dir:
        container = DependencyContainer({"artifacts_dir": temp_dir})
        
        # Define a simple test pipeline
        pipeline = PipelineDefinition(
            id="test_pipeline",
            name="test_pipeline",
            description="Pipeline for testing context types",
            params=[
                ParamDefinition(
                    name="transcript_path",
                    description="Path to the transcript file",
                    type="string",
                    required=True
                )
            ],
            steps=[
                StepConfig(name="load", plugin="load_transcript", depends_on=[]),
                StepConfig(name="summarize", plugin="content_summarize", depends_on=["load"])
            ]
        )
        
        # Register the pipeline and plugins
        registry = container.get_pipeline_registry()
        registry.register(pipeline)
        
        # Register mock plugins
        step_registry = container.get_step_registry()
        step_registry.register_or_override_plugin("load_transcript", MockLoadTranscriptPlugin)
        step_registry.register_or_override_plugin("content_summarize", MockSummarizerPlugin)
        
        # Create test transcript
        test_transcript = "Test transcript content"
        transcript_path = os.path.join(temp_dir, "input.txt")
        with open(transcript_path, "w") as f:
            f.write(test_transcript)
        
        # Run pipeline
        orchestrator = PipelineOrchestrator(container)
        context = PipelineContext(
            task_id="test_task",
            artifact_manager=container.get_artifact_manager()
        )
        context["transcript_path"] = transcript_path
        
        context = await orchestrator.run_pipeline(
            "test_pipeline",
            context
        )
        
        # Verify types after each step
        for step in pipeline.steps:
            # Get a fresh plugin instance for verification
            plugin = step_registry.get_plugin(step.plugin)
            verify_context_types(plugin, context) 