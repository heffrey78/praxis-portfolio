from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
import os
import json
import logging
from pathlib import Path
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager

logger = logging.getLogger(__name__)

@dataclass
class ScrapeConfig:
    url: str
    base_url: str = 'https://r.jina.ai'
    mock_mode: bool = False

@dataclass
class ScrapeResult:
    text: str
    metadata: Dict[str, Any]
    sanitized_url: str

class MockWebScraper:
    async def scrape(self, url: str) -> Tuple[str, dict]:
        text = "This is mock web content for testing"
        metadata = {
            "url": url,
            "title": "Mock Page Title",
            "description": "Mock description",
            "author": "Mock Author",
            "date": "2024-01-01"
        }
        return text, metadata

def _sanitize_url(url: str) -> str:
    sanitized = url.strip().replace('https://', '').replace('http://', '')
    return sanitized.replace('/', '_').replace('.', '_')

async def scrape_webpage(config: ScrapeConfig) -> ScrapeResult:
    """Pure function to scrape webpage content."""
    if config.mock_mode:
        scraper = MockWebScraper()
        text, metadata = await scraper.scrape(config.url)
    else:
        import requests
        
        response = requests.get(f"{config.base_url}/{config.url}")
        response.raise_for_status()
        
        content_type = response.headers.get('content-type', '')
        if 'application/json' in content_type:
            data = response.json()
            text = data['content']
            metadata = {
                'url': config.url,
                'title': data.get('title', ''),
                'description': data.get('description', ''),
                'author': data.get('author', ''),
                'date': data.get('date', ''),
            }
        else:
            text = response.text
            metadata = {
                'url': config.url,
                'title': config.url.split('/')[-1],
                'content_type': content_type
            }
    
    sanitized_url = _sanitize_url(config.url)
    return ScrapeResult(text, metadata, sanitized_url)

@dataclass
class WebScrapePluginConfig:
    base_url: str = 'https://r.jina.ai'
    mock_mode: bool = False

    @classmethod
    def from_dict(cls, config: Optional[Dict[str, Any]] = None) -> 'WebScrapePluginConfig':
        if config is None:
            config = {}
        return cls(
            base_url=config.get('base_url', 'https://r.jina.ai'),
            mock_mode=config.get('mock_mode', False)
        )

class WebScrapePlugin(PluginBase):
    """Plugin for scraping content from web pages.
    
    Requirements:
        - url: URL of the webpage to scrape
        
    Outputs:
        - text: Raw content from the webpage
        - file_path: Path to the saved text file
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
        "text": "Single text transcript from webpage content",
        "metadata": "Metadata about the scraped webpage",
        "transcript": "Processed text content extracted from the webpage"
    }

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ) -> None:
        super().__init__(artifact_manager, config, provider_manager)
        self.cfg = WebScrapePluginConfig.from_dict(config)

    async def run(self, context: PipelineContext) -> None:
        """Run the web scraping plugin."""
        # --- Enhancement: Find URL input flexibly ---
        url_to_use = None
        error_message = "Missing required URL input. Looked for context keys 'url' or 'current_url'."

        if "url" in context:
            url_to_use = context["url"]
            logger.debug("Using URL from context['url']")
        elif "current_url" in context:
            url_to_use = context["current_url"]
            logger.debug("Using URL from context['current_url']")
        
        if url_to_use is None:
             # Maybe log available keys for easier debugging?
             # logger.error(f"Could not find URL. Available context keys: {list(context.keys())}") 
             # Access internal data dictionary for keys if direct .keys() is not available
             context_keys = list(context._data.keys()) if hasattr(context, '_data') else []
             logger.error(f"Could not find URL. Available context keys: {context_keys}") 
             raise ValueError(error_message)
        
        if not isinstance(url_to_use, str) or not url_to_use.strip():
            raise ValueError(f"Invalid URL provided: '{url_to_use}'")
        # --- End Enhancement ---

        # self.validate_requirements(context) # Comment out or remove, validation done above
        
        # url = context["url"] # Use the determined url_to_use instead
        output_dir = context.artifacts_dir
        os.makedirs(output_dir, exist_ok=True)
        
        try:
            logger.info("Starting web scraping...")
            
            # Pure function call
            scrape_config = ScrapeConfig(
                url=url_to_use, # Use the determined url_to_use
                base_url=self.cfg.base_url,
                mock_mode=self.cfg.mock_mode
            )
            result = await scrape_webpage(scrape_config)
            
            # Save content to file
            file_path = os.path.join(output_dir, "text.txt")
            with open(file_path, "w") as f:
                f.write(result.text)
            
            # Save metadata to file
            metadata_path = os.path.join(output_dir, "metadata.json")
            with open(metadata_path, "w") as f:
                json.dump(result.metadata, f, indent=2)
            
            # Update context
            context["text"] = result.text
            context["file_path"] = file_path
            context["transcript"] = result.text
            context["transcript_path"] = file_path
            context["metadata"] = result.metadata
            context["metadata_path"] = metadata_path
            context["output_dir"] = output_dir
            
            logger.info(f"Scraped content saved to {file_path}")
            
        except Exception as e:
            logger.error(f"Web scraping failed: {str(e)}")
            raise
