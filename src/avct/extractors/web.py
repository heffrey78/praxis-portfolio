from pathlib import Path
import logging
import requests
import json
from typing import Dict, Any, Optional
from avct.core.pipeline import PipelineStage, WebContext

logger = logging.getLogger(__name__)

class WebExtractor(PipelineStage[WebContext]):
    def __init__(self):
        self.base_url = 'https://r.jina.ai'
    
    def _sanitize_url(self, url: str) -> str:
        """Sanitize URL for use in folder names."""
        sanitized = url.strip().replace('https://', '').replace('http://', '')

        if sanitized.endswith('/'):
            sanitized = sanitized[:-1]

        sanitized = sanitized.replace('/', '_').replace('.', '_')

        return sanitized
    
    def validate_dependencies(self, context: WebContext) -> bool:
        return context.source is not None and isinstance(context.source, str)
    
    def process(self, context: WebContext) -> WebContext:
        self.log_stage_start()
        try:
            url = context.source
            base_path = Path(context.base.output_dir)
            
            # Check if we're already in a sanitized directory
            current_dir = base_path.name
            sanitized_url = self._sanitize_url(url)
            
            # If current directory doesn't match sanitized URL, create a subdirectory
            if current_dir.lower() != sanitized_url.lower():
                folder_path = base_path / sanitized_url
            else:
                folder_path = base_path
                
            folder_path.mkdir(parents=True, exist_ok=True)
            
            # Make request to get content
            response = requests.get(f"{self.base_url}/{url}")
            response.raise_for_status()
            
            # Get content based on response type
            content_type = response.headers.get('content-type', '')
            if 'application/json' in content_type:
                data = response.json()
                content = data['content']
                metadata = {
                    'url': url,
                    'title': data.get('title', ''),
                    'description': data.get('description', ''),
                    'author': data.get('author', ''),
                    'date': data.get('date', ''),
                }
            else:
                # Handle plain text/markdown response
                content = response.text
                metadata = {
                    'url': url,
                    'title': url.split('/')[-1],
                    'content_type': content_type
                }
            
            # Save transcript
            transcript_path = folder_path / 'transcript.txt'
            with open(transcript_path, 'w') as f:
                f.write(content)
            context.base.transcript_path = str(transcript_path)
            context.base.transcript = content
            
            # Save metadata
            metadata_path = folder_path / 'metadata.json'
            with open(metadata_path, 'w') as f:
                json.dump(metadata, f, indent=2)
            context.base.metadata_path = str(metadata_path)
            
            # Update context output directory
            context.base.output_dir = str(folder_path)
            
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception(f"Failed to extract content from URL: {url}")
            raise 