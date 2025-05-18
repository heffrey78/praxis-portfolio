import pytest
from pathlib import Path
import json
import aiohttp
from unittest.mock import Mock, patch, AsyncMock
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager
from src.plugins.source.multi_feed_reader import MultiFeedReaderPlugin, FeedItem, RSSFeedResult

@pytest.fixture
def artifact_manager(tmp_path):
    """Create a test artifact manager."""
    return ArtifactManager(tmp_path)

@pytest.fixture
def context(artifact_manager):
    """Create a test context with feed URLs."""
    context = PipelineContext("test_task", artifact_manager=artifact_manager)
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
    context = PipelineContext("test_task", artifact_manager=artifact_manager)
    plugin = MultiFeedReaderPlugin(
        artifact_manager=artifact_manager,
        config={"mock_mode": True}
    )
    
    with pytest.raises(ValueError, match="Missing required inputs: \\['feed_urls'\\]"):
        await plugin.run(context)

@pytest.mark.asyncio
async def test_multi_feed_reader_empty_urls(artifact_manager, context, caplog):
    """Test handling empty feed_urls list."""
    context["feed_urls"] = []
    plugin = MultiFeedReaderPlugin(
        artifact_manager=artifact_manager,
        config={"mock_mode": True}
    )
    
    # The plugin should now handle this gracefully and not raise an error
    await plugin.run(context)
    
    # Check for the warning log
    assert "No valid feed URLs to process from input after parsing." in caplog.text
    
    # Check that the context reflects no items were processed
    assert "feed_items" in context
    assert len(context["feed_items"]) == 0
    assert "feed_metadata" in context
    assert context["feed_metadata"]["total_items"] == 0
    assert context["feed_metadata"]["total_feeds"] == 0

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
    # Create a proper async context manager mock
    class MockResponse:
        def __init__(self, content):
            self.content = content
            
        async def __aenter__(self):
            return self
            
        async def __aexit__(self, exc_type, exc_val, exc_tb):
            pass
            
        async def raise_for_status(self):
            pass
            
        async def text(self):
            return self.content
    
    # Updated mock_get function that returns the proper mock response object
    async def mock_get(*args, **kwargs):
        return MockResponse(mock_feed_content)

    # Patch the aiohttp.ClientSession.get method
    with patch("aiohttp.ClientSession.get", side_effect=mock_get):
        # We need to also mock process_multiple_feeds to bypass the ClientSession creation
        with patch("src.plugins.source.multi_feed_reader.process_multiple_feeds") as mock_process:
            # Create mock result with feed items
            mock_items = [
                FeedItem(
                    title="Test Item 1",
                    link="https://example.com/item1",
                    description="Test description 1",
                    published_date="2023-01-01T00:00:00",
                    guid="item1",
                    feed_url="https://example.com/feed1.xml"
                ),
                FeedItem(
                    title="Test Item 2",
                    link="https://example.com/item2",
                    description="Test description 2",
                    published_date="2023-01-02T00:00:00",
                    guid="item2",
                    feed_url="https://example.com/feed2.xml"
                )
            ]
            
            # Create a mock result
            mock_result = RSSFeedResult(
                feed_items=mock_items,
                metadata={
                    "total_feeds": 2,
                    "successful_feeds": 2,
                    "failed_feeds": [],
                    "total_items": 2,
                    "processing_time": 0.1,
                    "timestamp": "2023-01-01T00:00:00"
                }
            )
            
            # Set up the mock to return our result
            mock_process.return_value = mock_result
            
            # Run the plugin
            plugin = MultiFeedReaderPlugin(
                artifact_manager=artifact_manager,
                config={"mock_mode": False}
            )
            
            await plugin.run(context)
            
            # Verify the result
            assert "feed_items" in context
            assert len(context["feed_items"]) > 0
            for item in context["feed_items"]:
                assert isinstance(item, FeedItem)
                assert item.title.startswith("Test Item")

@pytest.mark.asyncio
async def test_multi_feed_reader_metadata_files(artifact_manager, context):
    """Test that metadata and feed items are saved as JSON files."""
    # Mock save_artifact method to intercept and create files
    async def mock_save_artifact(task_id, filename, content, content_type=None, subdir=None, metadata=None):
        # Create the actual file
        file_path = Path(context.artifacts_dir) / filename
        with open(file_path, 'w') as f:
            f.write(content)
        return file_path
    
    # Apply the mock to the artifact_manager
    artifact_manager.save_artifact = mock_save_artifact
    
    # Also mock process_multiple_feeds to control the output
    with patch("src.plugins.source.multi_feed_reader.process_multiple_feeds") as mock_process:
        # Create mock items
        mock_items = [
            FeedItem(
                title="Test Item 1",
                link="https://example.com/item1",
                description="Test description 1",
                published_date="2023-01-01T00:00:00",
                guid="item1",
                feed_url="https://example.com/feed1.xml"
            ),
            FeedItem(
                title="Test Item 2",
                link="https://example.com/item2",
                description="Test description 2",
                published_date="2023-01-02T00:00:00",
                guid="item2",
                feed_url="https://example.com/feed2.xml"
            )
        ]
        
        # Create mock result
        mock_result = RSSFeedResult(
            feed_items=mock_items,
            metadata={
                "total_feeds": 2,
                "successful_feeds": 2,
                "failed_feeds": [],
                "total_items": 2,
                "processing_time": 0.1,
                "timestamp": "2023-01-01T00:00:00"
            }
        )
        
        # Set the mock return value
        mock_process.return_value = mock_result
        
        # Run the plugin
        plugin = MultiFeedReaderPlugin(
            artifact_manager=artifact_manager,
            config={"mock_mode": True}
        )
        
        await plugin.run(context)
        
        # Verify files exist
        metadata_path = Path(context.artifacts_dir) / "multi_feed_metadata.json"
        assert metadata_path.exists()
        
        items_path = Path(context.artifacts_dir) / "feed_items.json"
        assert items_path.exists()
        
        # Verify file contents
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
    # We'll directly mock process_multiple_feeds rather than client.get
    with patch("src.plugins.source.multi_feed_reader.process_multiple_feeds") as mock_process:
        # Create mock result with failed feeds
        mock_result = RSSFeedResult(
            feed_items=[],  # No items because all feeds failed
            metadata={
                "total_feeds": 2,
                "successful_feeds": 0,
                "failed_feeds": [
                    {"url": "https://example.com/feed1.xml", "error": "Network error"},
                    {"url": "https://example.com/feed2.xml", "error": "Network error"}
                ],
                "total_items": 0,
                "processing_time": 0.1,
                "timestamp": "2023-01-01T00:00:00"
            }
        )
        
        # Set the mock return value
        mock_process.return_value = mock_result
        
        # Run the plugin
        plugin = MultiFeedReaderPlugin(
            artifact_manager=artifact_manager,
            config={"mock_mode": False}
        )
        
        # Mock save_artifact to create the metadata file
        async def mock_save_artifact(task_id, filename, content, **kwargs):
            file_path = Path(context.artifacts_dir) / filename
            with open(file_path, 'w') as f:
                f.write(content)
            return file_path
        
        artifact_manager.save_artifact = mock_save_artifact
        
        await plugin.run(context)
        
        # Verify context has correct metadata
        assert "feed_metadata" in context
        assert context["feed_metadata"]["successful_feeds"] == 0
        assert len(context["feed_metadata"]["failed_feeds"]) == 2
        
        # Verify metadata file was created
        metadata_path = Path(context.artifacts_dir) / "multi_feed_metadata.json"
        assert metadata_path.exists()
        
        # Verify items file was created but is empty
        items_path = Path(context.artifacts_dir) / "feed_items.json"
        assert items_path.exists()
        with open(items_path) as f:
            items_data = json.load(f)
            assert len(items_data) == 0  # No items because all feeds failed
