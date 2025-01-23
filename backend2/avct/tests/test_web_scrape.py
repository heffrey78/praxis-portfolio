import pytest
import os
from pathlib import Path
import tempfile
from ..context import AVCTContext
from ..plugins.web_scrape import WebScrapePlugin

@pytest.mark.asyncio
async def test_web_scrape_plugin():
    with tempfile.TemporaryDirectory() as temp_dir:
        context = AVCTContext(task_id="test_task", artifacts_dir=temp_dir)
        context["url"] = "https://example.com/article"
        
        config = {"mock_mode": True}
        plugin = WebScrapePlugin(config=config)
        await plugin.run(context)
        
        # Verify outputs
        assert "transcript_path" in context
        assert "metadata_path" in context
        assert "transcript" in context
        assert "metadata" in context
        
        # Verify file contents
        assert os.path.exists(context["transcript_path"])
        assert os.path.exists(context["metadata_path"])
        
        # Verify metadata structure
        metadata = context["metadata"]
        assert "url" in metadata
        assert "title" in metadata
        assert "description" in metadata
        assert "author" in metadata
        assert "date" in metadata

@pytest.mark.asyncio
async def test_web_scrape_missing_url():
    with tempfile.TemporaryDirectory() as temp_dir:
        context = AVCTContext(task_id="test_task", artifacts_dir=temp_dir)
        config = {"mock_mode": True}
        plugin = WebScrapePlugin(config=config)
        
        with pytest.raises(ValueError) as exc_info:
            await plugin.run(context)
        assert "No URL provided" in str(exc_info.value) 