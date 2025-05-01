from typing import Dict, Any, Optional, Tuple
import os
import json
import logging
from pathlib import Path

from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager

# Import new models and types
from .models import WebScrapeInput, WebScrapeOutput, WebScrapeConfig
from .types import ScrapeConfig, ScrapeResult

logger = logging.getLogger(__name__)

# --- Helper Functions (kept from original) ---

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
        # Use httpx for async requests
        import httpx
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{config.base_url}/{config.url}")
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

# --- Modern Plugin Implementation ---

class WebScrapePlugin(PluginBase):
    """Plugin for scraping content from web pages using modern Pydantic models."""

    # Declarative interface using Pydantic models
    input = WebScrapeInput
    output = WebScrapeOutput
    config = WebScrapeConfig

    # Plugin metadata (optional but good practice)
    NAME = "web_scrape"
    VERSION = "1.0.0"
    DESCRIPTION = "Scrapes text content and metadata from a given URL."

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ) -> None:
        raw_config = config or {}
        # Pass raw_config to super for potential base class logic, but ignore its self.cfg assignment
        super().__init__(artifact_manager, raw_config, provider_manager)
        
        # Explicitly initialize self.cfg with the correct Pydantic model within this subclass
        try:
            # Use the imported WebScrapeConfig directly
            self.cfg: WebScrapeConfig = WebScrapeConfig(**raw_config)
        except Exception as e:
            self.logger.error(f"Failed to parse configuration into WebScrapeConfig: {e}", exc_info=True)
            # Fallback to default values if parsing fails
            self.cfg: WebScrapeConfig = WebScrapeConfig() 
            self.logger.warning(f"Using default configuration for {self.NAME}")

    async def run(self, context: PipelineContext) -> WebScrapeOutput:
        """Run the web scraping plugin."""
        # Input validation is automatically handled by the framework
        # using the self.input model before this method is called.
        # The validated input is available in the context dictionary.
        # validated_input = context.get_inputs(self.input) # Assume method doesn't exist
        # url_to_use = validated_input.url
        
        # Access validated URL directly from context (assuming framework puts it there)
        # Use self.input.__fields__ to get the expected key name robustly
        url_field_name = list(self.input.model_fields.keys())[0] # Assuming 'url' is the first field
        if url_field_name not in context:
             raise ValueError("Missing required URL input")
        url_to_use = context[url_field_name]

        logger.info(f"Starting web scraping for URL: {url_to_use}")

        output_dir = context.artifacts_dir
        output_dir.mkdir(parents=True, exist_ok=True)

        try:
            # Prepare config for the pure scraping function
            scrape_config = ScrapeConfig(
                url=url_to_use,
                base_url=self.cfg.base_url,
                mock_mode=self.cfg.mock_mode
            )

            # Perform scraping
            result = await scrape_webpage(scrape_config)

            # Save artifacts using context helper
            text_file_path = await context.save_artifact("text.txt", result.text)
            metadata_file_path = await context.save_artifact(
                "metadata.json",
                json.dumps(result.metadata, indent=2)
            )

            logger.info(f"Scraped content saved to {text_file_path}")
            
            # Set values directly in context for backward compatibility with tests
            context["transcript"] = result.text
            context["metadata"] = result.metadata
            context["transcript_path"] = text_file_path
            context["metadata_path"] = metadata_file_path

            # Return the output model instance
            # The framework will automatically place fields into the context
            # based on the output model's declared compatible_with types.
            return WebScrapeOutput(
                text=result.text,
                metadata=result.metadata,
                transcript=result.text, # Provide transcript for compatibility
                text_file_path=text_file_path,
                metadata_file_path=metadata_file_path,
                output_dir=output_dir
            )

        except Exception as e:
            logger.error(f"Web scraping failed for {url_to_use}: {str(e)}")
            # Re-raise the exception to be handled by the DAG executor
            raise