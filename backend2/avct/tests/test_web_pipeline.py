import pytest
import os
import tempfile
from ..step_registry import StepRegistry
from ..orchestrator import PipelineOrchestrator
from ..context import AVCTContext
from ..dependency_container import DependencyContainer
from ..plugins.web_scrape import WebScrapePlugin
from ..plugins.plugin_base import PluginBase

class MockWebScrapePlugin(WebScrapePlugin):
    def __init__(self):
        super().__init__(mock_mode=True)

class MockSummarizerPlugin(PluginBase):
    async def run(self, context: AVCTContext) -> None:
        context["summary"] = "Mock summary"

class MockOverviewPlugin(PluginBase):
    async def run(self, context: AVCTContext) -> None:
        context["overview"] = "Mock overview"

class MockChapterDetectPlugin(PluginBase):
    async def run(self, context: AVCTContext) -> None:
        context["chapters"] = ["Chapter 1", "Chapter 2"]

class MockContentQAPlugin(PluginBase):
    async def run(self, context: AVCTContext) -> None:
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
    # Set up registry with all plugins
    registry = dependency_container.get_step_registry()

    registry.register_plugin("web_scrape", MockWebScrapePlugin)
    registry.register_plugin("content_summarize", MockSummarizerPlugin)
    registry.register_plugin("content_overview", MockOverviewPlugin)
    registry.register_plugin("chapter_detect", MockChapterDetectPlugin)
    registry.register_plugin("content_qa", MockContentQAPlugin)

    # Create orchestrator with injected dependencies
    orchestrator = PipelineOrchestrator(
        step_registry=registry,
        artifact_manager=dependency_container.get_artifact_manager()
    )
    
    # Create context with required input
    context = AVCTContext(
        task_id="test_task", 
        artifacts_dir=dependency_container._config['artifacts_dir']
    )
    context["url"] = "https://example.com/article"
    
    # Run the pipeline
    await orchestrator.runPipeline(context, "web_scrape")
    
    # Verify outputs
    assert "transcript" in context
    assert "summary" in context
    assert "overview" in context
    assert "chapters" in context
    assert "qa_pairs" in context 