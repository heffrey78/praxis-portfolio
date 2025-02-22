from typing import Dict, Any, List, Protocol
from pathlib import Path
import logging
from dataclasses import dataclass
import json
import asyncio
import aiohttp
import feedparser
from datetime import datetime
from xml.etree import ElementTree

from src.plugins.plugin_base import PluginBase
from src.core.context import PraxisContext

logger = logging.getLogger(__name__)

# Domain types
@dataclass(frozen=True)
class RSSFeedConfig:
    urls: list[str]
    output_dir: str
    max_items_per_feed: int = 10
    mock_mode: bool = False

@dataclass
class FeedItem:
    title: str
    link: str
    description: str
    published_date: str
    guid: str
    feed_url: str  # source feed
    
@dataclass
class RSSFeedResult:
    feed_items: list[FeedItem]
    metadata: Dict[str, Any]

# Protocol for feed processing
class MultiFeedReader(Protocol):
    async def process(self, config: RSSFeedConfig) -> RSSFeedResult:
        """Process multiple RSS feeds."""
        ...

# Pure functions for feed processing
async def fetch_feed(session: aiohttp.ClientSession, url: str) -> str:
    """Fetch RSS feed content."""
    async with session.get(url) as response:
        response.raise_for_status()
        return await response.text()

def parse_feed_item(entry: Dict[str, Any], feed_url: str) -> FeedItem:
    """Parse a single feed entry into a FeedItem."""
    return FeedItem(
        title=entry.get('title', ''),
        link=entry.get('link', ''),
        description=entry.get('description', ''),
        published_date=entry.get('published', datetime.now().isoformat()),
        guid=entry.get('id', entry.get('link', '')),
        feed_url=feed_url
    )

async def process_single_feed(session: aiohttp.ClientSession, url: str, max_items: int) -> List[FeedItem]:
    """Process a single RSS feed."""
    try:
        content = await fetch_feed(session, url)
        feed = feedparser.parse(content)
        
        items = []
        for entry in feed.entries[:max_items]:
            items.append(parse_feed_item(entry, url))
        
        return items
    except Exception as e:
        logger.error(f"Error processing feed {url}: {str(e)}")
        return []

async def create_mock_feed_items(url: str, max_items: int) -> List[FeedItem]:
    """Create mock feed items for testing."""
    items = []
    for i in range(max_items):
        items.append(FeedItem(
            title=f"Mock Item {i+1} from {url}",
            link=f"https://example.com/item{i+1}",
            description=f"This is a mock feed item {i+1} from {url}",
            published_date=datetime.now().isoformat(),
            guid=f"mock-{url}-{i+1}",
            feed_url=url
        ))
    return items

async def process_multiple_feeds(config: RSSFeedConfig) -> RSSFeedResult:
    """Process multiple RSS feeds in parallel."""
    all_items = []
    failed_feeds = []
    start_time = datetime.now()
    
    if config.mock_mode:
        for url in config.urls:
            items = await create_mock_feed_items(url, config.max_items_per_feed)
            all_items.extend(items)
    else:
        async with aiohttp.ClientSession() as session:
            tasks = []
            for url in config.urls:
                task = process_single_feed(session, url, config.max_items_per_feed)
                tasks.append(task)
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for url, result in zip(config.urls, results):
                if isinstance(result, Exception):
                    logger.error(f"Failed to process feed {url}: {str(result)}")
                    failed_feeds.append({"url": url, "error": str(result)})
                else:
                    all_items.extend(result)
    
    end_time = datetime.now()
    processing_time = (end_time - start_time).total_seconds()
    
    metadata = {
        "total_feeds": len(config.urls),
        "successful_feeds": len(config.urls) - len(failed_feeds),
        "failed_feeds": failed_feeds,
        "total_items": len(all_items),
        "processing_time": processing_time,
        "timestamp": end_time.isoformat()
    }
    
    return RSSFeedResult(feed_items=all_items, metadata=metadata)

def create_transcript_from_items(items: List[FeedItem]) -> str:
    """Create a transcript from feed items."""
    transcript_parts = []
    for item in items:
        transcript_parts.extend([
            f"Title: {item.title}",
            f"Description: {item.description}",
            "---"  # Separator between items
        ])
    return "\n".join(transcript_parts)

def update_context(result: RSSFeedResult) -> Dict[str, Any]:
    """Update context with feed processing results."""
    return {
        "feed_items": result.feed_items,
        "feed_metadata": result.metadata,
        "transcript": create_transcript_from_items(result.feed_items)
    }

@dataclass
class MultiFeedReaderPluginConfig:
    mock_mode: bool = False
    max_items_per_feed: int = 10

class MultiFeedReaderPlugin(PluginBase):
    """Plugin for processing multiple RSS feeds in parallel.
    
    Requirements:
        - feed_urls: List of RSS feed URLs to process
        
    Outputs:
        - feed_items: List of processed feed items
        - feed_metadata: Dictionary containing processing metadata
        - transcript: Combined feed content in transcript format for analysis
        
    Config Options:
        - max_items_per_feed: Maximum number of items to process per feed (default: 10)
        - mock_mode: If True, creates mock feed items instead of fetching (default: False)
    """
    
    requirements = ["feed_urls"]
    outputs = ["feed_items", "feed_metadata", "transcript"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"feed_urls"}
    OUTPUT_TYPES = {"feed_items", "feed_metadata", "transcript"}
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "feed_urls": "List of RSS feed URLs to process",
        "feed_items": "List of processed feed items",
        "feed_metadata": "Metadata about the feed processing",
        "transcript": "Combined feed content in transcript format"
    }

    def __init__(
        self,
        artifact_manager=None,
        config: Dict[str, Any] = None,
        provider_manager=None
    ):
        super().__init__(artifact_manager=artifact_manager, config=config, provider_manager=provider_manager)
        config = config or {}
        self.cfg = MultiFeedReaderPluginConfig(
            mock_mode=config.get("mock_mode", False),
            max_items_per_feed=config.get("max_items_per_feed", 10)
        )
    
    async def run(self, context: PraxisContext) -> None:
        """Run the plugin to process multiple RSS feeds."""
        self.validate_requirements(context)
        
        # Get URLs from context, handling both list and comma-separated string
        urls = context["feed_urls"]
        if isinstance(urls, str):
            urls = [url.strip() for url in urls.split(",")]
        elif not isinstance(urls, list):
            raise ValueError("feed_urls must be a list or comma-separated string")
            
        if not urls:
            raise ValueError("feed_urls cannot be empty")
            
        try:
            logger.info(f"Starting processing of {len(urls)} feeds")
            
            # Process feeds using pure function
            config = RSSFeedConfig(
                urls=urls,
                output_dir=str(context.artifacts_dir),
                max_items_per_feed=self.cfg.max_items_per_feed,
                mock_mode=self.cfg.mock_mode
            )
            result = await process_multiple_feeds(config)
                
            # Update context with results
            context.update(update_context(result))
            
            # Save metadata artifact
            await context.save_artifact(
                "multi_feed_metadata.json",
                json.dumps(result.metadata, indent=2)
            )
            
            # Save individual feed items as JSON for reference
            items_by_feed = {}
            for item in result.feed_items:
                if item.feed_url not in items_by_feed:
                    items_by_feed[item.feed_url] = []
                items_by_feed[item.feed_url].append(vars(item))
                
            await context.save_artifact(
                "feed_items.json",
                json.dumps(items_by_feed, indent=2)
            )
            
            logger.info(f"Successfully processed {result.metadata['successful_feeds']} feeds")
            
        except Exception as e:
            logger.error(f"Failed to process feeds: {str(e)}", exc_info=True)
            raise RuntimeError(f"Failed to process feeds: {str(e)}")
