import pytest
import tempfile
from pathlib import Path
from src.core.orchestrator import PipelineOrchestrator
from src.core.context import PipelineContext
from src.core.dependency_container import DependencyContainer
from src.plugins.plugin_base import PluginBase
from src.core.pipeline_definition import PipelineDefinition, StepConfig, ParamDefinition

class MockWebScrapePlugin(PluginBase):
    INPUT_TYPES = {"url"}
    OUTPUT_TYPES = {"webpage_content", "webpage_metadata"}
    TYPE_DESCRIPTIONS = {
        "url": "URL of the webpage to scrape",
        "webpage_content": "Raw content of the webpage",
        "webpage_metadata": "Metadata about the webpage"
    }
    
    async def create_mock_webpage(self) -> tuple[str, dict]:
        content = "Mock webpage content"
        metadata = {"title": "Mock Page", "author": "Mock Author"}
        return content, metadata
    
    async def run(self, context):
        self.context = context
        if "url" not in context:
            raise ValueError("No URL provided")
            
        content, metadata = await self.create_mock_webpage()
        context["transcript"] = content
        context["transcript_path"] = str(Path(context.artifacts_dir) / "transcript.txt")
        context["metadata"] = metadata
        context["metadata_path"] = str(Path(context.artifacts_dir) / "metadata.json")

class MockSummarizerPlugin(PluginBase):
    INPUT_TYPES = {"webpage_content"}
    OUTPUT_TYPES = {"summary", "key_points", "themes"}
    TYPE_DESCRIPTIONS = {
        "webpage_content": "Content to summarize",
        "summary": "Generated summary of the content",
        "key_points": "Key points extracted from the content",
        "themes": "Main themes identified in the content"
    }
    
    async def create_mock_summary(self) -> tuple[str, list, list]:
        summary = "Mock summary"
        key_points = ["Point 1", "Point 2"]
        themes = [{"title": "Theme 1", "description": "Description 1"}]
        return summary, key_points, themes
    
    async def run(self, context):
        self.context = context
        summary, key_points, themes = await self.create_mock_summary()
        context["summary"] = summary
        context["key_points"] = key_points
        context["themes"] = themes

class MockOverviewPlugin(PluginBase):
    INPUT_TYPES = {"webpage_content"}
    OUTPUT_TYPES = {"overview", "key_questions"}
    TYPE_DESCRIPTIONS = {
        "webpage_content": "Content to create overview from",
        "overview": "Generated overview of the content",
        "key_questions": "Key questions about the content"
    }
    
    async def create_mock_overview(self) -> tuple[str, list]:
        overview = "Mock overview"
        key_questions = ["Question 1?", "Question 2?"]
        return overview, key_questions
    
    async def run(self, context):
        self.context = context
        overview, key_questions = await self.create_mock_overview()
        context["overview"] = overview
        context["key_questions"] = key_questions

class MockChapterDetectPlugin(PluginBase):
    INPUT_TYPES = {"webpage_content"}
    OUTPUT_TYPES = {"chapters"}
    TYPE_DESCRIPTIONS = {
        "webpage_content": "Content to detect chapters in",
        "chapters": "Detected chapters with summaries"
    }
    
    async def create_mock_chapters(self) -> list:
        return [
            {"title": "Chapter 1", "summary": "Summary 1"},
            {"title": "Chapter 2", "summary": "Summary 2"}
        ]
    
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
        return [
            {"question": "Q1?", "answer": "A1"},
            {"question": "Q2?", "answer": "A2"}
        ]
    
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
async def test_web_scrape_pipeline(dependency_container):
    registry = dependency_container.get_step_registry()
    
    # Register mock plugins
    registry.register_or_override_plugin("web_scrape", MockWebScrapePlugin)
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
    context["url"] = "https://example.com"
    
    # Define pipeline
    pipeline_def = PipelineDefinition(
        id="test_pipeline",
        name="Web Scrape Pipeline",
        description="Pipeline for testing web scraping and analysis",
        params=[
            ParamDefinition(
                name="url",
                required=True,
                description="URL of the webpage to scrape",
                type="string"
            )
        ],
        steps=[
            StepConfig(
                name="scrape",
                plugin="web_scrape",
                depends_on=[]
            ),
            StepConfig(
                name="summarize",
                plugin="content_summarize",
                depends_on=["scrape"]
            ),
            StepConfig(
                name="overview",
                plugin="content_overview",
                depends_on=["scrape"]
            ),
            StepConfig(
                name="chapters",
                plugin="chapter_detect",
                depends_on=["scrape"]
            ),
            StepConfig(
                name="qa",
                plugin="content_qa",
                depends_on=["chapters"]
            )
        ]
    )
    
    # Run pipeline
    await orchestrator.runPipeline(context, pipeline_def)
    
    # Verify outputs
    assert "transcript" in context
    assert "transcript_path" in context
    assert "metadata" in context
    assert "metadata_path" in context
    assert "summary" in context
    assert "key_points" in context
    assert "themes" in context
    assert "overview" in context
    assert "key_questions" in context
    assert "chapters" in context
    assert "qa_pairs" in context

@pytest.mark.asyncio
async def test_web_scrape_plugin(dependency_container):
    registry = dependency_container.get_step_registry()
    plugin = MockWebScrapePlugin()
    
    # Create context with URL
    context = PipelineContext(
        task_id="test_task",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    context["url"] = "https://example.com"
    
    # Run plugin
    await plugin.run(context)
    
    # Verify outputs
    assert "transcript" in context
    assert "transcript_path" in context
    assert "metadata" in context
    assert "metadata_path" in context

@pytest.mark.asyncio
async def test_web_scrape_missing_url(dependency_container):
    registry = dependency_container.get_step_registry()
    plugin = MockWebScrapePlugin()
    
    # Create context without URL
    context = PipelineContext(
        task_id="test_task",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    
    # Run plugin and expect error
    with pytest.raises(ValueError) as exc_info:
        await plugin.run(context)
    assert "No URL provided" in str(exc_info.value) 