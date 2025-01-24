import os
import json
import logging
from dataclasses import dataclass
from typing import Optional, Tuple, Dict, Any
from pathlib import Path
from ..plugin_base import PluginBase
from avct.context import AVCTContext
from avct.artifact_manager import ArtifactManager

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
    def scrape(self, url: str) -> Tuple[str, dict]:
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

def scrape_webpage(config: ScrapeConfig) -> ScrapeResult:
    """Pure function to scrape webpage content."""
    if config.mock_mode:
        scraper = MockWebScraper()
        content, metadata = scraper.scrape(config.url)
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

    def __init__(self, openai_client=None, artifact_manager=None, config=None):
        super().__init__(openai_client, artifact_manager, config)
        self.base_url = config.get('base_url', 'https://r.jina.ai') if config else 'https://r.jina.ai'
        self.mock_mode = config.get('mock_mode', False) if config else False
            
    async def run(self, context: AVCTContext) -> None:
        if "url" not in context:
            raise ValueError("No URL provided")
            
        url = context["url"]
        output_dir = context.artifacts_dir
        os.makedirs(output_dir, exist_ok=True)
        
        try:
            # Pure function call
            scrape_config = ScrapeConfig(url=url, base_url=self.base_url, mock_mode=self.mock_mode)
            result = scrape_webpage(scrape_config)
            
            # Side effects: Save files and update context
            current_dir = Path(output_dir).name
            if current_dir != result.sanitized_url:
                output_dir = os.path.join(output_dir, result.sanitized_url)
                os.makedirs(output_dir, exist_ok=True)
                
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