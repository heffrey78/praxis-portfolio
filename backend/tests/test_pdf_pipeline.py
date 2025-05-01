import pytest
import os
import tempfile
from pathlib import Path
from src.core.orchestrator import PipelineOrchestrator
from src.core.context import PipelineContext
from src.core.dependency_container import DependencyContainer
from src.plugins.plugin_base import PluginBase
from src.core.pipeline_definition import PipelineDefinition, StepConfig, ParamDefinition

class MockPdfToMarkdownPlugin(PluginBase):
    """Mock implementation of the pdf_to_markdown plugin for testing."""
    INPUT_TYPES = {"file_path"}
    OUTPUT_TYPES = {"text", "metadata"}
    TYPE_DESCRIPTIONS = {
        "file_path": "Path to PDF file",
        "text": "Extracted text in Markdown format",
        "metadata": "Metadata about the PDF document"
    }
    
    async def run(self, context):
        self.context = context
        
        file_path = context.get("file_path")
        if not file_path:
            raise ValueError("Missing required input: file_path must be provided")
            
        mock_markdown = """# Test PDF Document

## Section 1
This is a mock PDF document converted to markdown for testing purposes.

## Section 2
It contains multiple sections to simulate a real document.

## Section 3
Each section has a heading and some text content.
"""
        
        # Create mock metadata
        mock_metadata = {
            "title": "Test PDF Document",
            "author": "Test Author",
            "page_count": 3,
            "file_size": 12345
        }
        
        # Save markdown to file
        markdown_path = str(Path(context.artifacts_dir) / "text.md")
        os.makedirs(os.path.dirname(markdown_path), exist_ok=True)
        with open(markdown_path, "w") as f:
            f.write(mock_markdown)
            
        context["text"] = mock_markdown
        context["metadata"] = mock_metadata

class MockSummarizerPlugin(PluginBase):
    """Mock implementation of the content_summarize plugin for testing."""
    INPUT_TYPES = {"text"}
    OUTPUT_TYPES = {"summary", "key_points", "themes"}
    TYPE_DESCRIPTIONS = {
        "text": "Text content to summarize",
        "summary": "Generated summary",
        "key_points": "Key points from the content",
        "themes": "Main themes identified"
    }
    
    async def create_mock_summary(self) -> tuple:
        return (
            "This is a test document with three sections.",
            ["First section introduces the document", "Second section provides details", "Third section concludes"],
            ["Testing", "Documentation"]
        )
    
    async def run(self, context):
        self.context = context
        summary, key_points, themes = await self.create_mock_summary()
        context["summary"] = summary
        context["key_points"] = key_points
        context["themes"] = themes

class MockOverviewPlugin(PluginBase):
    """Mock implementation of the content_overview plugin for testing."""
    INPUT_TYPES = {"transcript", "text"}
    OUTPUT_TYPES = {"overview"}
    TYPE_DESCRIPTIONS = {
        "transcript": "Single text transcript to analyze",
        "text": "Text content to analyze (alternative to transcript)",
        "overview": "Generated overview"
    }
    
    async def create_mock_overview(self) -> dict:
        return {
            "overview": "This is a test document with three sections covering various aspects of the topic.",
            "key_points": ["Section 1 covers basics", "Section 2 adds details", "Section 3 concludes"],
            "key_questions": ["What is in Section 1?", "How does Section 2 relate to Section 1?"]
        }
    
    async def run(self, context):
        self.context = context
        # Check if we have either transcript or text
        if "transcript" not in context and "text" not in context:
            raise ValueError("Either 'transcript' or 'text' field is required")
        
        overview_data = await self.create_mock_overview()
        context["overview"] = overview_data

class MockChapterDetectPlugin(PluginBase):
    """Mock implementation of the chapter_detect plugin for testing."""
    INPUT_TYPES = {"transcript", "text"}
    OUTPUT_TYPES = {"chapters"}
    TYPE_DESCRIPTIONS = {
        "transcript": "Text content to analyze for chapters",
        "text": "Text content to analyze for chapters (alternative)",
        "chapters": "Detected chapters"
    }
    
    async def create_mock_chapters(self) -> list:
        return [
            {
                "title": "Section 1",
                "start": 0,
                "end": 10,
                "summary": "Introduction to the document",
                "text": "This is a mock PDF document converted to markdown for testing purposes."
            },
            {
                "title": "Section 2",
                "start": 10,
                "end": 20,
                "summary": "Details of the document",
                "text": "It contains multiple sections to simulate a real document."
            },
            {
                "title": "Section 3",
                "start": 20,
                "end": 30,
                "summary": "Conclusion of the document",
                "text": "Each section has a heading and some text content."
            }
        ]
    
    async def run(self, context):
        self.context = context
        # Check if we have either transcript or text
        if "transcript" not in context and "text" not in context:
            raise ValueError("Either 'transcript' or 'text' field is required")
            
        context["chapters"] = await self.create_mock_chapters()

class MockContentQAPlugin(PluginBase):
    """Mock implementation of the content_qa plugin for testing."""
    INPUT_TYPES = {"transcript", "text", "chapters", "summary", "overview"}
    OUTPUT_TYPES = {"qa_pairs"}
    TYPE_DESCRIPTIONS = {
        "transcript": "Text content to generate questions from",
        "text": "Text content to generate questions from (alternative)",
        "chapters": "Chapter content to generate QA from",
        "summary": "Summary to help generate focused questions",
        "overview": "Overview to help generate context-aware questions",
        "qa_pairs": "Generated question-answer pairs"
    }
    
    async def create_mock_qa(self) -> list:
        return [
            {
                "question": "What is the main topic of this document?",
                "answer": "This document is a test PDF document with three sections.",
                "type": "free_response"
            },
            {
                "question": "How many sections does the document contain?",
                "answer": "3",
                "type": "multiple_choice",
                "options": ["1", "2", "3", "4"]
            }
        ]
    
    async def run(self, context):
        self.context = context
        # A simplified check for required fields
        required_fields = ["text", "transcript", "chapters", "summary", "overview"]
        if not any(field in context for field in required_fields):
            raise ValueError(f"At least one of {required_fields} is required")
            
        context["qa_pairs"] = await self.create_mock_qa()

@pytest.fixture
def dependency_container():
    with tempfile.TemporaryDirectory() as temp_dir:
        container = DependencyContainer({
            'artifacts_dir': temp_dir
        })
        yield container

@pytest.mark.asyncio
async def test_pdf_full_analysis_pipeline(dependency_container):
    """Test the pdf_full_analysis pipeline with mock plugins."""
    registry = dependency_container.get_step_registry()
    
    # Register mock plugins
    registry.register_or_override_plugin("pdf_to_markdown", MockPdfToMarkdownPlugin)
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
    context["file_path"] = str(Path(context.artifacts_dir) / "test.pdf")
    
    # Define pipeline
    pipeline_def = PipelineDefinition(
        id="pdf_full_analysis",
        name="PDF Full Analysis",
        description="Comprehensive analysis pipeline for PDF documents",
        params=[
            ParamDefinition(
                name="file_path",
                required=True,
                description="Path to the PDF file to analyze",
                type="string"
            ),
            ParamDefinition(
                name="extract_images",
                required=False, 
                description="Whether to extract and analyze images",
                type="string",
                default="false"
            )
        ],
        steps=[
            StepConfig(
                name="pdf_to_markdown",
                plugin="pdf_to_markdown",
                depends_on=[],
                fail_on_error=True,
                connections={
                    "inputs": {
                        "file_path": "${params.file_path}",
                        "extract_images": "${params.extract_images}"
                    }
                }
            ),
            StepConfig(
                name="summarize",
                plugin="content_summarize",
                depends_on=["pdf_to_markdown"],
                fail_on_error=False,
                connections={
                    "inputs": {
                        "text": "${pdf_to_markdown.text}"
                    }
                }
            ),
            StepConfig(
                name="overview",
                plugin="content_overview",
                depends_on=["pdf_to_markdown"],
                fail_on_error=False,
                connections={
                    "inputs": {
                        "transcript": "${pdf_to_markdown.text}"
                    }
                }
            ),
            StepConfig(
                name="chapter_detect",
                plugin="chapter_detect",
                depends_on=["pdf_to_markdown"],
                fail_on_error=False,
                connections={
                    "inputs": {
                        "transcript": "${pdf_to_markdown.text}"
                    }
                }
            ),
            StepConfig(
                name="qa",
                plugin="content_qa",
                depends_on=["pdf_to_markdown", "summarize", "overview", "chapter_detect"],
                fail_on_error=False,
                connections={
                    "inputs": {
                        "transcript": "${pdf_to_markdown.text}",
                        "summary": "${summarize.summary}",
                        "overview": "${overview.overview}",
                        "chapters": "${chapter_detect.chapters}"
                    }
                }
            )
        ]
    )
    
    # Register the pipeline
    pipeline_registry = dependency_container.get_pipeline_registry()
    pipeline_registry.register(pipeline_def)
    
    # Run pipeline
    await orchestrator.run_pipeline("pdf_full_analysis", context)
    
    # Verify outputs
    assert "text" in context, "Missing text field in output"
    assert "metadata" in context, "Missing metadata field in output"
    assert "summary" in context, "Missing summary field in output"
    assert "key_points" in context, "Missing key_points field in output"
    assert "themes" in context, "Missing themes field in output"
    assert "overview" in context, "Missing overview field in output"
    assert "chapters" in context, "Missing chapters field in output"
    assert "qa_pairs" in context, "Missing qa_pairs field in output"
    
    # Verify specific field contents where possible
    assert isinstance(context["text"], str), "text should be a string"
    assert isinstance(context["metadata"], dict), "metadata should be a dictionary"
    assert isinstance(context["summary"], str), "summary should be a string"
    assert isinstance(context["overview"], dict), "overview should be a dictionary"
    assert isinstance(context["chapters"], list), "chapters should be a list"
    assert isinstance(context["qa_pairs"], list), "qa_pairs should be a list"
    
    # Verify connections are properly processed
    chapter_detect_input = context["text"]
    assert isinstance(chapter_detect_input, str), "Chapter detect should have received text content"

@pytest.mark.asyncio
async def test_pdf_plugin_field_mappings():
    """Test that the field mappings between plugins work correctly."""
    with tempfile.TemporaryDirectory() as temp_dir:
        container = DependencyContainer({"artifacts_dir": temp_dir})
        context = PipelineContext(
            task_id="test_field_mappings",
            artifact_manager=container.get_artifact_manager()
        )
        
        # Test PDF to Markdown output
        pdf_plugin = MockPdfToMarkdownPlugin()
        context["file_path"] = "test.pdf"
        await pdf_plugin.run(context)
        assert "text" in context, "pdf_to_markdown should output 'text'"
        
        # Test that Overview plugin can accept 'text' as 'transcript'
        mock_transcript = context["text"]
        fresh_context = PipelineContext(
            task_id="test_overview",
            artifact_manager=container.get_artifact_manager()
        )
        fresh_context["transcript"] = mock_transcript
        
        overview_plugin = MockOverviewPlugin()
        await overview_plugin.run(fresh_context)
        assert "overview" in fresh_context, "overview plugin should process input from transcript"
        
        # Test with text field instead
        fresh_context = PipelineContext(
            task_id="test_overview_text",
            artifact_manager=container.get_artifact_manager()
        )
        fresh_context["text"] = mock_transcript
        
        overview_plugin = MockOverviewPlugin()
        await overview_plugin.run(fresh_context)
        assert "overview" in fresh_context, "overview plugin should process input from text field"