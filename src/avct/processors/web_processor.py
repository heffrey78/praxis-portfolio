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
                
                # Start with basic results
                results = {
                    'name': os.path.basename(context.base.output_dir),
                    'transcript_path': f"/api/download/{os.path.basename(context.base.output_dir)}/transcript.txt",
                    'metadata_path': f"/api/download/{os.path.basename(context.base.output_dir)}/metadata.json"
                }
                
                # Add optional results if they exist
                if os.path.exists(os.path.join(context.base.output_dir, 'summary.txt')):
                    results['summary_path'] = f"/api/download/{os.path.basename(context.base.output_dir)}/summary.txt"
                
                if os.path.exists(os.path.join(context.base.output_dir, 'chapters.json')):
                    results['chapters_path'] = f"/api/download/{os.path.basename(context.base.output_dir)}/chapters.json"
                
                if os.path.exists(os.path.join(context.base.output_dir, 'qa_pairs.json')):
                    results['qa_pairs_path'] = f"/api/download/{os.path.basename(context.base.output_dir)}/qa_pairs.json"
                
                if os.path.exists(os.path.join(context.base.output_dir, 'overview.json')):
                    results['overview_path'] = f"/api/download/{os.path.basename(context.base.output_dir)}/overview.json"
                
                return results
            
            return {
                'name': os.path.basename(context.base.output_dir),
                'transcript_path': f"/api/download/{os.path.basename(context.base.output_dir)}/transcript.txt",
                'metadata_path': f"/api/download/{os.path.basename(context.base.output_dir)}/metadata.json"
            }
            
        except Exception as e:
            logger.exception(f"Failed to process URL: {url}")
            raise 