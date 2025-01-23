import logging
from pathlib import Path
from typing import Dict, Any, Optional
import os

from avct.core.base import BaseProcessor
from avct.extractors.web import WebExtractor
from avct.processors.summarization import ContentSummarizer
from avct.core.pipeline import WebContext, PipelineContext
from avct.core.ai_client import OpenAIClient
from avct.core.processing_options import ProcessingOptions

logger = logging.getLogger(__name__)

class WebProcessor(BaseProcessor):
    def __init__(self, openai_api_key: Optional[str] = None, model: str = 'gpt-4o'):
        super().__init__(openai_api_key=openai_api_key, model=model)
        self.web_extractor = WebExtractor()
        
        # Use gpt-3.5-turbo for chapter detection
        chapter_ai_client = OpenAIClient(api_key=openai_api_key, model='gpt-4o-mini')
        # Use specified model for summarization
        summary_ai_client = OpenAIClient(api_key=openai_api_key, model=model)
        
        self.summarization_processor = ContentSummarizer(summary_ai_client, context_type='web', chapter_ai_client=chapter_ai_client)
    
    def process_url(self, url: str, output_dir: str, options: Dict[str, Any]) -> Dict[str, Any]:
        try:
            base_context = PipelineContext(output_dir=output_dir)
            context = WebContext(source=url, base=base_context)
            context = self.web_extractor.process(context)
            
            if context.base.transcript_path:
                # Convert dictionary options to ProcessingOptions object
                processing_options = ProcessingOptions.from_dict(options)
                
                # Use the output directory set by WebExtractor
                summary_results = self.summarization_processor.process_with_options(
                    context.base.transcript_path,
                    None,
                    context.base.output_dir,  # Use the directory where transcript was saved
                    processing_options
                )
                
                results = {
                    'transcript_path': context.base.transcript_path,
                    'metadata_path': context.base.metadata_path
                }
                results.update(summary_results)
                return results
            
            return {
                'transcript_path': context.base.transcript_path,
                'metadata_path': context.base.metadata_path
            }
            
        except Exception as e:
            logger.exception(f"Failed to process URL: {url}")
            raise 