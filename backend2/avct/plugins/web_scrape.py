import os
import json
import logging
from typing import Optional, Tuple
from pathlib import Path
from .plugin_base import PluginBase
from ..context import AVCTContext

logger = logging.getLogger(__name__)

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

class WebScrapePlugin(PluginBase):
    def __init__(self, mock_mode: bool = False):
        self.mock_mode = mock_mode
        
    async def run(self, context: AVCTContext) -> None:
        if "url" not in context:
            raise ValueError("No URL provided")
            
        url = context["url"]
        output_dir = context.artifacts_dir
        os.makedirs(output_dir, exist_ok=True)
        
        try:
            if self.mock_mode:
                scraper = MockWebScraper()
                content, metadata = scraper.scrape(url)
            else:
                import requests
                from bs4 import BeautifulSoup
                
                response = requests.get(url)
                response.raise_for_status()
                soup = BeautifulSoup(response.text, 'html.parser')
                content = soup.get_text()
                metadata = {
                    "url": url,
                    "title": soup.title.string if soup.title else "",
                    "description": soup.find("meta", {"name": "description"})["content"] if soup.find("meta", {"name": "description"}) else "",
                }
                
            # Save content to file
            transcript_path = os.path.join(output_dir, "transcript.txt")
            with open(transcript_path, "w") as f:
                f.write(content)
                
            # Save metadata to file
            metadata_path = os.path.join(output_dir, "metadata.json")
            with open(metadata_path, "w") as f:
                json.dump(metadata, f, indent=2)
                
            context["transcript"] = content
            context["transcript_path"] = transcript_path
            context["metadata"] = metadata
            context["metadata_path"] = metadata_path
            logger.info(f"Scraped content saved to {transcript_path}")
            
        except Exception as e:
            logger.error(f"Failed to scrape webpage: {str(e)}")
            raise 