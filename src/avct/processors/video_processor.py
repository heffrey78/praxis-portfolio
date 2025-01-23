from avct.core.ai_client import OllamaClient, OpenAIClient
from avct.core.base import BaseProcessor
from avct.core.processing_options import ProcessingOptions
from avct.extractors.audio import AudioExtractor
from avct.extractors.visual import VisualExtractor
from avct.processors.summarization import ContentSummarizer
import yt_dlp
from typing import Any, Dict
from pathlib import Path
import os
import json


class VideoProcessor(BaseProcessor):
    """Processor for AudioVideo Compression Toolkit videos with modular processing options."""

    def __init__(self, openai_api_key: str, model: str = "gpt-4o", whisper_model: str = "tiny"):
        super().__init__(openai_api_key)
        self.logger.info(f"Initializing VideoProcessor with model={model}, whisper_model={whisper_model}")

        # Initialize AI client based on model type
        if model.startswith("gpt"):
            self.logger.info("Using OpenAI client")
            self.ai_client = OpenAIClient(api_key=self.openai_api_key, model=model)
        else:
            self.logger.info("Using Ollama client")
            self.ai_client = OllamaClient(model=model)

        # Initialize extractors
        self.audio_extractor = AudioExtractor(whisper_model=whisper_model, ai_client=self.ai_client)
        self.visual_extractor = VisualExtractor()

        # Initialize additional processors with AI client
        self.summarization_processor = ContentSummarizer(self.ai_client)
        self.logger.info("VideoProcessor initialization complete")

    def get_video_id(self, video_url: str) -> tuple[str, str]:
        """Extract video ID and title from AudioVideo Compression Toolkit URL."""
        try:
            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'extract_flat': True
            }
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(video_url, download=False)
                return info['id'], info['title']
                
        except Exception as e:
            self.logger.error(f"Failed to get video ID: {str(e)}")
            raise

    def process_video(self,
                     video_url: str,
                     output_dir: str,
                     options: Dict[str, bool]) -> Dict[str, Any]:
        """Process a video with specified options."""
        try:
            self.logger.info("=== Starting Video Processing ===")
            self.logger.info(f"Video URL: {video_url}")
            self.logger.info(f"Output directory: {output_dir}")
            self.logger.info(f"Raw options received: {options}")
            
            # Convert dict options to ProcessingOptions
            processing_options = ProcessingOptions.from_dict(options)
            self.logger.info(f"Processed options: {vars(processing_options)}")
            self.logger.info(f"Overwrite flag: {processing_options.overwrite}")
            self._validate_options(processing_options)
            
            results = {}
            video_id, video_title = self.get_video_id(video_url)
            results['video_title'] = video_title  # Add title to results immediately
            video_dir = Path(output_dir)
            self.logger.info(f"Video-specific directory: {video_dir}")

            # Create the video directory if it doesn't exist
            video_dir.mkdir(parents=True, exist_ok=True)
            self.logger.info(f"Created/ensured video directory: {video_dir}")

            # Always process metadata first
            self.logger.info("=== Starting Metadata Processing ===")
            metadata_results = self.audio_extractor.process_with_options(
                video_url, 
                str(video_dir), 
                ProcessingOptions(mp3_download=False, transcript=False)  # Only extract metadata
            )
            results.update(metadata_results)
            self.logger.info(f"Metadata processing completed with results: {metadata_results}")

            # Process audio to get transcript
            self.logger.info("=== Starting Audio Processing ===")
            self.logger.info(f"Processing options for audio: {vars(processing_options)}")
            audio_results = self.audio_extractor.process_with_options(video_url, str(video_dir), processing_options)
            self.logger.info(f"Audio processing raw results: {audio_results}")
            results.update(audio_results)
            self.logger.info(f"Audio processing completed with results: {audio_results}")

            # Process overview and summaries
            if 'transcript_path' in audio_results:
                self.logger.info("=== Starting Content Processing ===")
                self.logger.info(f"Transcript path: {audio_results['transcript_path']}")
                self.logger.info(f"Chapters path: {results.get('chapters_path')}")
                summary_results = self.summarization_processor.process_with_options(
                    audio_results['transcript_path'],
                    results.get('chapters_path'),
                    str(video_dir),
                    processing_options
                )
                self.logger.info(f"Raw summary results: {summary_results}")
                results.update(summary_results)
                self.logger.info(f"Content processing completed with results: {summary_results}")

            # Process visual content if needed
            if processing_options.key_image_time_stamps or processing_options.main_speaker_detection or processing_options.ocr_extraction:
                self.logger.info("=== Starting Visual Processing ===")
                visual_results = self.visual_extractor.process_with_options(video_url, str(video_dir), processing_options)
                results.update(visual_results)
                self.logger.info(f"Visual processing completed with results: {visual_results}")

            self.logger.info("=== Video Processing Complete ===")
            self.logger.info(f"Final results: {results}")
            return results

        except Exception as e:
            self.logger.error(f"Video processing failed: {str(e)}")
            raise