from typing import Dict, Any, List, Protocol, Optional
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
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager

logger = logging.getLogger(__name__)

# Domain types
@dataclass(frozen=True)
class MultiFeedConfig:
    feed_urls: List[str]
    output_dir: str
    max_items: int = 10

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
        logger.info(f"Processing single feed: {url}")
        content = await fetch_feed(session, url)
        logger.debug(f"Fetched content for {url} (first 500 chars): {content[:500]}")
        
        feed = feedparser.parse(content)
        
        # Check for parsing errors (bozo bit)
        if feed.bozo:
            bozo_exception_details = str(feed.bozo_exception) if hasattr(feed, 'bozo_exception') else "Unknown parsing error"
            logger.warning(f"Feedparser encountered an error (bozo) parsing {url}. Details: {bozo_exception_details}")
            if not hasattr(feed, 'entries') or not isinstance(feed.entries, list):
                logger.error(f"Feed.entries is not a valid list after bozo error for {url}. Returning empty list.")
                return [] 
        
        if not hasattr(feed, 'entries') or not isinstance(feed.entries, list):
            logger.error(f"Feed.entries is not a list or does not exist for {url} even after parsing. Parsed feed object: {feed}")
            return []

        items = []
        logger.debug(f"Found {len(feed.entries)} entries in feed {url}. Processing max {max_items} items.")
        for entry_idx, entry in enumerate(feed.entries[:max_items]):
            if entry_idx >= max_items:
                break
            logger.debug(f"Processing entry {entry_idx + 1} for {url}: {entry.get('title', 'No Title')}")
            items.append(parse_feed_item(entry, url))
        
        logger.info(f"Successfully processed {len(items)} items from {url}")
        return items
    except Exception as e:
        logger.error(f"Error processing feed {url}: {type(e).__name__} - {str(e)}", exc_info=True)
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
    all_items: List[FeedItem] = []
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
                if isinstance(result, list):  # Check if result is a list of FeedItems
                    all_items.extend(result)
                else:
                    error_msg = str(result) if isinstance(result, Exception) else "Unknown error"
                    logger.error(f"Failed to process feed {url}: {error_msg}")
                    failed_feeds.append({"url": url, "error": error_msg})
    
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

def create_text_from_items(items: List[FeedItem]) -> str:
    """Create a text from feed items."""
    text_parts = []
    for item in items:
        text_parts.extend([
            f"Title: {item.title}",
            f"Description: {item.description}",
            "---"  # Separator between items
        ])
    return "\n".join(text_parts)

def update_context(result: RSSFeedResult) -> Dict[str, Any]:
    """Update context with feed processing results."""
    return {
        "feed_items": result.feed_items,
        "feed_metadata": result.metadata,
        "text": create_text_from_items(result.feed_items)
    }

@dataclass
class MultiFeedReaderPluginConfig:
    mock_mode: bool = False
    max_items_per_feed: int = 10

    @classmethod
    def from_dict(cls, config: Optional[Dict[str, Any]] = None) -> 'MultiFeedReaderPluginConfig':
        if config is None:
            config = {}
        
        # Ensure max_items_per_feed is an integer
        raw_max_items = config.get("max_items_per_feed", 10)
        try:
            parsed_max_items = int(raw_max_items)
        except (ValueError, TypeError):
            logger.warning(f"Invalid value for max_items_per_feed: '{raw_max_items}'. Using default value 10.")
            parsed_max_items = 10
            
        return cls(
            mock_mode=config.get("mock_mode", False),
            max_items_per_feed=parsed_max_items
        )

class MultiFeedReaderPlugin(PluginBase):
    """Plugin for processing multiple RSS feeds in parallel.
    
    Requirements:
        - feed_urls: List of RSS feed URLs to process
        
    Outputs:
        - feed_items: List of processed feed items
        - feed_metadata: Dictionary containing processing metadata
        - text: Combined feed content in text format for analysis
        
    Config Options:
        - max_items_per_feed: Maximum number of items to process per feed (default: 10)
        - mock_mode: If True, creates mock feed items instead of fetching (default: False)
    """
    
    requirements = ["feed_urls"]
    outputs = ["feed_items", "feed_metadata", "text"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"feed_urls"}
    OUTPUT_TYPES = {"feed_items", "feed_metadata", "text"}
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "feed_urls": "List of RSS feed URLs to process",
        "feed_items": "List of processed feed items",
        "feed_metadata": "Metadata about the feed processing",
        "text": "Combined feed content in text format"
    }

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ) -> None:
        super().__init__(artifact_manager, config, provider_manager)
        self.cfg = MultiFeedReaderPluginConfig.from_dict(config)

    async def process_feeds(self, context: PipelineContext, config: MultiFeedConfig) -> List[FeedItem]:
        """Process multiple RSS/Atom feeds."""
        items_by_feed: Dict[str, List[FeedItem]] = {}
        errors = []
        
        for feed_url in config.feed_urls:
            try:
                feed_items = await self.process_feed(context, feed_url)
                if feed_items:
                    items_by_feed[feed_url] = feed_items
            except Exception as e:
                logger.error(f"Failed to process feed {feed_url}: {e}")
                errors.append(f"Error processing {feed_url}: {str(e)}")
        
        # Combine all items
        all_items = []
        for items in items_by_feed.values():
            all_items.extend(items)
            
        return all_items

    async def run(self, context: PipelineContext) -> None:
        """Run the plugin to process multiple RSS feeds."""
        self.validate_requirements(context)
        
        feed_urls_input = context.get("feed_urls")
        logger.debug(f"MultiFeedReader: Received feed_urls_input: {feed_urls_input} (type: {type(feed_urls_input)})" )

        actual_urls: List[str] = []
        if isinstance(feed_urls_input, list):
            if all(isinstance(item, str) for item in feed_urls_input):
                actual_urls = feed_urls_input
            else:
                logger.error(f"feed_urls list contains non-string elements: {feed_urls_input}")
                raise ValueError("feed_urls, if a list, must contain only strings.")
        elif isinstance(feed_urls_input, str):
            try:
                # Attempt to parse as JSON list
                parsed_as_json = json.loads(feed_urls_input)
                if isinstance(parsed_as_json, list) and all(isinstance(item, str) for item in parsed_as_json):
                    actual_urls = parsed_as_json
                    logger.info(f"Parsed feed_urls from JSON string to list: {actual_urls}")
                elif isinstance(parsed_as_json, str): # JSON string was just a plain string e.g. \"http://url\"
                    actual_urls = [parsed_as_json]
                    logger.info(f"Parsed feed_urls from JSON string to single URL list: {actual_urls}")
                else:
                    logger.warning(f"feed_urls string '{feed_urls_input}' parsed as JSON but was not a list of strings or a single string. Type: {type(parsed_as_json)}. Treating as single URL.")
                    actual_urls = [feed_urls_input.strip()]
            except json.JSONDecodeError:
                # Not JSON, assume comma-separated or just a single URL
                logger.info(f"feed_urls string '{feed_urls_input}' not JSON. Assuming comma-separated or single URL.")
                actual_urls = [url.strip() for url in feed_urls_input.split(',') if url.strip()]
        else:
            raise ValueError(f"feed_urls parameter must be a list of strings or a string. Got {type(feed_urls_input)}")

        if not actual_urls:
            logger.warning("No valid feed URLs to process from input after parsing.")
            empty_result = RSSFeedResult(feed_items=[], metadata={"total_feeds": 0, "successful_feeds": 0, "failed_feeds": [], "total_items": 0, "processing_time": 0, "timestamp": datetime.now().isoformat()})
            context.update(update_context(empty_result))
            await context.save_artifact("multi_feed_metadata.json", json.dumps(empty_result.metadata, indent=2))
            await context.save_artifact("feed_items.json", json.dumps({}, indent=2)) # Empty items
            return

        logger.info(f"MultiFeedReader: Final URLs to process: {actual_urls}")
            
        try:
            logger.info(f"Starting processing of {len(actual_urls)} feeds")
            
            # Process feeds using pure function
            config = RSSFeedConfig(
                urls=actual_urls,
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
            items_by_feed: Dict[str, List[Dict[str, Any]]] = {}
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

    async def process_feed(self, context: PipelineContext, feed_url: str) -> List[FeedItem]:
        """Process a single RSS/Atom feed."""
        try:
            async with aiohttp.ClientSession() as session:
                content = await fetch_feed(session, feed_url)
                feed = feedparser.parse(content)
                
                items = []
                for entry in feed.entries[:self.cfg.max_items_per_feed]:
                    items.append(parse_feed_item(entry, feed_url))
                
                return items
        except Exception as e:
            logger.error(f"Error processing feed {feed_url}: {str(e)}")
            return []
