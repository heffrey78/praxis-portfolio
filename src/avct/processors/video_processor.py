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

            # Early check for existing files if overwrite is False
            if not processing_options.overwrite and video_dir.exists():
                self.logger.info("Found existing processed content and overwrite=False")
                transcript_path = video_dir / 'transcript.txt'
                qa_pairs_path = video_dir / 'qa_pairs.json'
                overview_path = video_dir / 'overview.json'
                
                # Check if we need to generate Q&A pairs or overview
                needs_qa = processing_options.qa_generation and not qa_pairs_path.exists()
                needs_overview = processing_options.overview and not overview_path.exists()
                
                if transcript_path.exists():
                    self.logger.info("Using existing transcript")
                    results['transcript_path'] = str(transcript_path)
                    
                    # Check for other existing files
                    summary_path = video_dir / 'summary.txt'
                    chapters_path = video_dir / 'chapters.json'
                    chapter_summaries_path = video_dir / 'chapter_summaries.json'
                    screenshots_metadata = video_dir / 'screenshots.json'
                    metadata_path = video_dir / 'video_metadata.json'
                    
                    if summary_path.exists():
                        results['summary_path'] = str(summary_path)
                    if chapters_path.exists():
                        results['chapters_path'] = str(chapters_path)
                    if chapter_summaries_path.exists():
                        results['chapter_summaries_path'] = str(chapter_summaries_path)
                    if overview_path.exists():
                        results['overview_path'] = str(overview_path)
                    if screenshots_metadata.exists():
                        results['screenshots_metadata'] = str(screenshots_metadata)
                        results['screenshots_dir'] = str(video_dir / "screenshots")
                    if metadata_path.exists():
                        results['metadata_path'] = str(metadata_path)
                    if qa_pairs_path.exists():
                        results['qa_pairs_path'] = str(qa_pairs_path)
                    
                    # If we only need to generate Q&A pairs or overview, do that and return
                    if needs_qa or needs_overview:
                        self.logger.info("Processing additional content for existing transcript")
                        content_results = self.summarization_processor.process_with_options(
                            transcript_path=str(transcript_path),
                            chapters_path=str(chapters_path) if chapters_path.exists() else None,
                            output_dir=str(video_dir),
                            options=processing_options
                        )
                        # Update results with new content
                        results.update(content_results)
                        return results
                        
                    self.logger.info("Returning existing results")
                    return results

            # If overwrite is enabled, delete the video-specific directory
            if processing_options.overwrite:
                self.logger.info(f"Overwrite enabled - attempting to delete directory: {video_dir}")
                if video_dir.exists():
                    try:
                        import shutil
                        shutil.rmtree(video_dir)
                        self.logger.info(f"Successfully deleted directory: {video_dir}")
                    except Exception as e:
                        self.logger.error(f"Failed to delete directory {video_dir}: {str(e)}")
                else:
                    self.logger.info(f"Directory does not exist yet: {video_dir}")

            # Process audio to get transcript
            self.logger.info("=== Starting Audio Processing ===")
            audio_results = self.audio_extractor.process_with_options(video_url, str(video_dir), processing_options)
            results.update(audio_results)
            self.logger.info(f"Audio processing completed with results: {audio_results}")

            # Process overview and summaries
            if 'transcript_path' in audio_results:
                self.logger.info("=== Starting Content Processing ===")
                summary_results = self.summarization_processor.process_with_options(
                    audio_results['transcript_path'],
                    results.get('chapters_path'),
                    str(video_dir),
                    processing_options
                )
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