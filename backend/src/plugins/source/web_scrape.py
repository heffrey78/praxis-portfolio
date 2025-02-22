import os
import json
import logging
from dataclasses import dataclass
from typing import Tuple, Dict, Any
from pathlib import Path
from src.plugins.plugin_base import PluginBase
from src.core.context import PraxisContext

logger = logging.getLogger(__name__)

@dataclass
class ScrapeConfig:
    url: str
    base_url: str = 'https://r.jina.ai'
    mock_mode: bool = False

@dataclass
class ScrapeResult:
    content: str
    metadata: Dict[str, Any]
    sanitized_url: str

class MockWebScraper:
    async def scrape(self, url: str) -> Tuple[str, dict]:
        content = "This is mock web content for testing"
        metadata = {
            "url": url,
            "title": "Mock Page Title",
            "description": "Mock description",
            "author": "Mock Author",
            "date": "2024-01-01"
        }
        return content, metadata

def _sanitize_url(url: str) -> str:
    sanitized = url.strip().replace('https://', '').replace('http://', '')
    return sanitized.replace('/', '_').replace('.', '_')

async def scrape_webpage(config: ScrapeConfig) -> ScrapeResult:
    """Pure function to scrape webpage content."""
    if config.mock_mode:
        scraper = MockWebScraper()
        content, metadata = await scraper.scrape(config.url)
    else:
        import requests
        
        response = requests.get(f"{config.base_url}/{config.url}")
        response.raise_for_status()
        
        content_type = response.headers.get('content-type', '')
        if 'application/json' in content_type:
            data = response.json()
            content = data['content']
            metadata = {
                'url': config.url,
                'title': data.get('title', ''),
                'description': data.get('description', ''),
                'author': data.get('author', ''),
                'date': data.get('date', ''),
            }
        else:
            content = response.text
            metadata = {
                'url': config.url,
                'title': config.url.split('/')[-1],
                'content_type': content_type
            }
    
    sanitized_url = _sanitize_url(config.url)
    return ScrapeResult(content, metadata, sanitized_url)

@dataclass
class WebScrapePluginConfig:
    base_url: str = 'https://r.jina.ai'
    mock_mode: bool = False

class WebScrapePlugin(PluginBase):
    """Plugin for scraping content from web pages.
    
    Requirements:
        - url: URL of the webpage to scrape
        
    Outputs:
        - transcript: Raw content from the webpage
        - transcript_path: Path to the saved content file
        - metadata: Dictionary containing page metadata (title, description, etc)
        - metadata_path: Path to the saved metadata file
        - output_dir: Directory containing all saved artifacts
        
    Config Options:
        - base_url: Base URL for relative paths (default: "https://r.jina.ai")
        - mock_mode: If True, returns mock content instead of scraping (default: False)
    """
    
    requirements = ["url"]
    outputs = ["transcript", "transcript_path", "metadata", "metadata_path", "output_dir"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"web_url"}  # URL of webpage to scrape
    OUTPUT_TYPES = {"transcript", "metadata"}  # Produces transcript and metadata
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "web_url": "URL of a webpage to process",
        "transcript": "Single text transcript from webpage content",
        "metadata": "Metadata about the scraped webpage"
    }

    def __init__(
        self,
        artifact_manager=None,
        config: Dict[str, Any] = None,
        provider_manager=None
    ):
        super().__init__(artifact_manager=artifact_manager, config=config, provider_manager=provider_manager)
        config = config or {}
        self.cfg = WebScrapePluginConfig(
            base_url=config.get('base_url', 'https://r.jina.ai'),
            mock_mode=config.get('mock_mode', False)
        )
            
    async def run(self, context: PraxisContext) -> None:
        self.validate_requirements(context)
            
        url = context["url"]
        output_dir = context.artifacts_dir
        os.makedirs(output_dir, exist_ok=True)
        
        try:
            # Pure function call
            scrape_config = ScrapeConfig(
                url=url, 
                base_url=self.cfg.base_url, 
                mock_mode=self.cfg.mock_mode
            )
            result = await scrape_webpage(scrape_config)
                
            # Save content to file
            transcript_path = os.path.join(output_dir, "transcript.txt")
            with open(transcript_path, "w") as f:
                f.write(result.content)
                
            # Save metadata to file
            metadata_path = os.path.join(output_dir, "metadata.json")
            with open(metadata_path, "w") as f:
                json.dump(result.metadata, f, indent=2)
                
            # Update context
            context["transcript"] = result.content
            context["transcript_path"] = transcript_path
            context["metadata"] = result.metadata
            context["metadata_path"] = metadata_path
            context["output_dir"] = output_dir
            logger.info(f"Scraped content saved to {transcript_path}")
            
        except Exception as e:
            logger.error(f"Failed to scrape webpage: {str(e)}")
            raise
