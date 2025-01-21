"""Media processors for video and audio content."""
from typing import Dict, Any, Optional
import logging
from ..core.base import BaseProcessor
from ..core.processing_options import ProcessingOptions
from ..core.ai_client import OpenAIClient, OllamaClient
from ..extractors.audio import AudioExtractor
from .summarization import ContentSummarizer
from pathlib import Path

logger = logging.getLogger(__name__)

class AudioProcessor(BaseProcessor):
    """Processor for audio files with modular processing options."""
    
    def __init__(self, openai_api_key: str, model: str = "gpt-4o", whisper_model: str = "tiny"):
        super().__init__(openai_api_key)
        
        # Initialize AI client based on model type
        if model.startswith("gpt"):
            self.ai_client = OpenAIClient(api_key=self.openai_api_key, model=model)
        else:
            self.ai_client = OllamaClient(model=model)
        
        # Initialize processors with AI client
        self.audio_extractor = AudioExtractor(whisper_model=whisper_model, ai_client=self.ai_client)
        self.summarization_processor = ContentSummarizer(self.ai_client)
    
    def process_audio(self, 
                     audio_path: str, 
                     output_dir: str, 
                     options: Dict[str, bool]) -> Dict[str, Any]:
        """Process an audio file with specified options."""
        self.logger.info(f"Processing audio file: {audio_path}")
        
        # Convert dict options to ProcessingOptions
        processing_options = ProcessingOptions.from_dict(options)
        self._validate_options(processing_options)
        
        try:
            # If overwrite is enabled, delete all existing files
            output_path = Path(output_dir)
            if processing_options.overwrite:
                self.logger.info("Overwrite option enabled, deleting existing files...")
                if output_path.exists():
                    for file in output_path.glob('*'):
                        try:
                            if file.is_file():
                                file.unlink()
                                self.logger.info(f"Deleted {file}")
                        except Exception as e:
                            self.logger.warning(f"Failed to delete {file}: {str(e)}")

            results = self.audio_extractor.process_with_options(
                audio_path,
                output_dir,
                processing_options,
                is_video=False
            )
            
            # Generate enhanced summaries if needed
            if processing_options.transcript_summary or processing_options.chapter_summary:
                summary_results = self.summarization_processor.process_with_options(
                    results.get('transcript_path'),
                    results.get('chapters_path'),
                    output_dir,
                    processing_options
                )
                results.update(summary_results)
            
            return results
            
        except Exception as e:
            self.logger.error(f"Audio processing failed: {str(e)}")
            raise
