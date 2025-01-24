import pytest
import os
import tempfile
from pathlib import Path
from ..step_registry import StepRegistry
from ..orchestrator import PipelineOrchestrator
from ..context import AVCTContext
from ..dependency_container import DependencyContainer
from ..plugins.source.web_scrape import WebScrapePlugin
from ..plugins.plugin_base import PluginBase
from ..pipeline_definition import PipelineDefinition, StepConfig, ParamDefinition
from ..plugins.transform.content_summarize import ContentSummarizePlugin
from ..plugins.transform.content_overview import ContentOverviewPlugin
from ..plugins.transform.chapter_detect import ChapterDetectPlugin
from ..plugins.transform.content_qa import ContentQAPlugin

class MockWebScrapePlugin(PluginBase):
    async def run(self, context):
        if "url" not in context:
            raise ValueError("No URL provided")
            
        context["transcript"] = "Mock webpage content"
        context["transcript_path"] = str(Path(context.artifacts_dir) / "transcript.txt")
        context["metadata"] = {"title": "Mock Page", "author": "Mock Author"}
        context["metadata_path"] = str(Path(context.artifacts_dir) / "metadata.json")

class MockSummarizerPlugin(PluginBase):
    async def run(self, context):
        context["summary"] = "Mock summary"
        context["key_points"] = ["Point 1", "Point 2"]
        context["themes"] = [{"title": "Theme 1", "description": "Description 1"}]

class MockOverviewPlugin(PluginBase):
    async def run(self, context):
        context["overview"] = "Mock overview"
        context["key_questions"] = ["Question 1?", "Question 2?"]

class MockChapterDetectPlugin(PluginBase):
    async def run(self, context):
        context["chapters"] = [
            {"title": "Chapter 1", "summary": "Summary 1"},
            {"title": "Chapter 2", "summary": "Summary 2"}
        ]

class MockContentQAPlugin(PluginBase):
    async def run(self, context):
        context["qa_pairs"] = [
            {"question": "Q1?", "answer": "A1"},
            {"question": "Q2?", "answer": "A2"}
        ]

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
    context = AVCTContext(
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
    context = AVCTContext(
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
    context = AVCTContext(
        task_id="test_task",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    
    # Run plugin and expect error
    with pytest.raises(ValueError) as exc_info:
        await plugin.run(context)
    assert "No URL provided" in str(exc_info.value) 