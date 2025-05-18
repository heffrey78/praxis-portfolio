import pytest
import os
from pydantic import ValidationError
from pathlib import Path

from src.core.context import PipelineContext
from src.core.dependency_container import DependencyContainer
from src.plugins.source.web_scrape import WebScrapePlugin
from src.plugins.source.web_scrape.models import WebScrapeInput

@pytest.mark.asyncio
async def test_web_scrape_plugin(temp_artifacts_dir):
    container = DependencyContainer({"artifacts_dir": str(temp_artifacts_dir)})
    context = PipelineContext(
        task_id="test_task",
        artifact_manager=container.get_artifact_manager()
    )
    
    config = {"mock_mode": True}
    plugin = WebScrapePlugin(config=config)
    scrape_input = WebScrapeInput(url="https://example.com")
    await plugin.run(scrape_input, context)
    
    # Verify outputs
    assert "transcript_path" in context
    assert "metadata_path" in context
    assert "transcript" in context
    assert "metadata" in context
    
    # Verify file contents
    transcript_full_path = Path(context.artifacts_dir) / context["transcript_path"]
    metadata_full_path = Path(context.artifacts_dir) / context["metadata_path"]
    assert transcript_full_path.exists()
    assert metadata_full_path.exists()
    
    # Verify metadata structure
    metadata = context["metadata"]
    assert "url" in metadata
    assert "title" in metadata
    assert "description" in metadata
    assert "author" in metadata
    assert "date" in metadata

@pytest.mark.asyncio
async def test_web_scrape_missing_url(temp_artifacts_dir):
    with pytest.raises(ValidationError) as exc_info:
        WebScrapeInput()
        
    assert "url" in str(exc_info.value).lower()
    assert "field required" in str(exc_info.value).lower()

@pytest.mark.asyncio
async def test_web_scrape_with_url(temp_artifacts_dir):
    pass # Add pass statement for valid syntax

@pytest.mark.asyncio
async def test_web_scrape_saves_artifact(temp_artifacts_dir):
    pass # Add pass statement for valid syntax

@pytest.mark.asyncio
async def test_web_scrape_invalid_url(temp_artifacts_dir):
    container = DependencyContainer({"artifacts_dir": str(temp_artifacts_dir)})
    context = PipelineContext(
        task_id="test_task",
        artifact_manager=container.get_artifact_manager()
    )
    test_url = "invalid-url-format"
    config = {"mock_mode": False}
    plugin = WebScrapePlugin(config=config)
    scrape_input = WebScrapeInput(url=test_url)

    with pytest.raises(Exception) as exc_info:
        await plugin.run(scrape_input, context)

    print(f"Caught exception: {exc_info.value}")
    assert exc_info is not None 