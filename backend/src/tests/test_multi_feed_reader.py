import pytest
from pathlib import Path
import json
import aiohttp
from unittest.mock import Mock, patch, AsyncMock
from src.core.context import PraxisContext
from src.core.artifact_manager import ArtifactManager
from src.plugins.source.multi_feed_reader import MultiFeedReaderPlugin, FeedItem

@pytest.fixture
def artifact_manager(tmp_path):
    """Create a test artifact manager."""
    return ArtifactManager(tmp_path)

@pytest.fixture
def context(artifact_manager):
    """Create a test context with feed URLs."""
    context = PraxisContext("test_task", artifact_manager=artifact_manager)
    context["feed_urls"] = [
        "https://example.com/feed1.xml",
        "https://example.com/feed2.xml"
    ]
    return context

@pytest.fixture
def mock_feed_content():
    """Create mock RSS feed content."""
    return """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
        <channel>
            <title>Test Feed</title>
            <link>https://example.com</link>
            <description>Test feed for unit tests</description>
            <item>
                <title>Test Item 1</title>
                <link>https://example.com/item1</link>
                <description>Test description 1</description>
                <pubDate>Mon, 01 Jan 2024 12:00:00 GMT</pubDate>
                <guid>https://example.com/item1</guid>
            </item>
            <item>
                <title>Test Item 2</title>
                <link>https://example.com/item2</link>
                <description>Test description 2</description>
                <pubDate>Mon, 01 Jan 2024 13:00:00 GMT</pubDate>
                <guid>https://example.com/item2</guid>
            </item>
        </channel>
    </rss>"""

@pytest.mark.asyncio
async def test_multi_feed_reader_single_feed(artifact_manager, context):
    """Test processing a single feed."""
    context["feed_urls"] = [context["feed_urls"][0]]  # Just use first feed
    plugin = MultiFeedReaderPlugin(
        artifact_manager=artifact_manager,
        config={"mock_mode": True}
    )
    
    await plugin.run(context)
    
    assert "feed_items" in context
    assert len(context["feed_items"]) > 0
    assert isinstance(context["feed_items"][0], FeedItem)
    
    assert "feed_metadata" in context
    assert context["feed_metadata"]["total_feeds"] == 1
    assert context["feed_metadata"]["successful_feeds"] == 1

@pytest.mark.asyncio
async def test_multi_feed_reader_multiple_feeds(artifact_manager, context):
    """Test processing multiple feeds."""
    plugin = MultiFeedReaderPlugin(
        artifact_manager=artifact_manager,
        config={"mock_mode": True}
    )
    
    await plugin.run(context)
    
    assert "feed_items" in context
    assert len(context["feed_items"]) > 0
    for item in context["feed_items"]:
        assert isinstance(item, FeedItem)
    
    assert "feed_metadata" in context
    assert context["feed_metadata"]["total_feeds"] == 2
    assert context["feed_metadata"]["successful_feeds"] == 2

@pytest.mark.asyncio
async def test_multi_feed_reader_missing_urls(artifact_manager):
    """Test handling missing feed_urls in context."""
    context = PraxisContext("test_task", artifact_manager=artifact_manager)
    plugin = MultiFeedReaderPlugin(
        artifact_manager=artifact_manager,
        config={"mock_mode": True}
    )
    
    with pytest.raises(ValueError, match="Missing required inputs: \\['feed_urls'\\]"):
        await plugin.run(context)

@pytest.mark.asyncio
async def test_multi_feed_reader_empty_urls(artifact_manager, context):
    """Test handling empty feed_urls list."""
    context["feed_urls"] = []
    plugin = MultiFeedReaderPlugin(
        artifact_manager=artifact_manager,
        config={"mock_mode": True}
    )
    
    with pytest.raises(ValueError, match="feed_urls cannot be empty"):
        await plugin.run(context)

@pytest.mark.asyncio
async def test_multi_feed_reader_max_items(artifact_manager, context):
    """Test respecting max_items_per_feed limit."""
    plugin = MultiFeedReaderPlugin(
        artifact_manager=artifact_manager,
        config={
            "mock_mode": True,
            "max_items_per_feed": 5
        }
    )
    
    await plugin.run(context)
    
    items_by_feed = {}
    for item in context["feed_items"]:
        if item.feed_url not in items_by_feed:
            items_by_feed[item.feed_url] = []
        items_by_feed[item.feed_url].append(item)
    
    for feed_items in items_by_feed.values():
        assert len(feed_items) <= 5

@pytest.mark.asyncio
async def test_multi_feed_reader_real_feed(artifact_manager, context, mock_feed_content):
    """Test processing a real feed (mocked HTTP responses)."""
    async def mock_get(*args, **kwargs):
        mock_response = AsyncMock()
        mock_response.raise_for_status = AsyncMock()
        mock_response.text = AsyncMock(return_value=mock_feed_content)
        mock_response.__aenter__ = AsyncMock(return_value=mock_response)
        mock_response.__aexit__ = AsyncMock()
        return mock_response

    with patch("aiohttp.ClientSession.get", side_effect=mock_get):
        plugin = MultiFeedReaderPlugin(
            artifact_manager=artifact_manager,
            config={"mock_mode": False}
        )
        
        await plugin.run(context)
        
        assert "feed_items" in context
        assert len(context["feed_items"]) > 0
        for item in context["feed_items"]:
            assert isinstance(item, FeedItem)
            assert item.title.startswith("Test Item")

@pytest.mark.asyncio
async def test_multi_feed_reader_metadata_files(artifact_manager, context):
    """Test that metadata and feed items are saved as JSON files."""
    plugin = MultiFeedReaderPlugin(
        artifact_manager=artifact_manager,
        config={"mock_mode": True}
    )
    
    await plugin.run(context)
    
    metadata_path = Path(context.artifacts_dir) / "multi_feed_metadata.json"
    assert metadata_path.exists()
    
    items_path = Path(context.artifacts_dir) / "feed_items.json"
    assert items_path.exists()
    
    with open(metadata_path) as f:
        metadata = json.load(f)
        assert "total_feeds" in metadata
        assert "successful_feeds" in metadata
        assert "processing_time" in metadata
    
    with open(items_path) as f:
        items_by_feed = json.load(f)
        assert len(items_by_feed) > 0
        for feed_url, items in items_by_feed.items():
            assert isinstance(items, list)
            assert len(items) > 0
            for item in items:
                assert "title" in item
                assert "link" in item
                assert "description" in item

@pytest.mark.asyncio
async def test_multi_feed_reader_feed_error(artifact_manager, context):
    """Test handling feed processing errors."""
    async def mock_get(*args, **kwargs):
        raise aiohttp.ClientError("Network error")

    with patch("aiohttp.ClientSession.get", side_effect=mock_get):
        plugin = MultiFeedReaderPlugin(
            artifact_manager=artifact_manager,
            config={"mock_mode": False}
        )
        
        await plugin.run(context)
        
        assert "feed_metadata" in context
        assert context["feed_metadata"]["successful_feeds"] == 0
        assert len(context["feed_metadata"]["failed_feeds"]) == 2
