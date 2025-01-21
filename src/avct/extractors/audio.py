"""Audio extraction and transcription functionality using pipeline pattern."""
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
import os
import json
import logging
import whisper
import yt_dlp
from datetime import timedelta
import tempfile
from pathlib import Path
from ..core.base import ContentExtractor
from ..core.processing_options import ProcessingOptions
from ..core.ai_client import AIClient
from ..core.metadata import VideoMetadataHandler
from .visual import PipelineStage  # Reuse base pipeline stage

# Configure logger
logger = logging.getLogger(__name__)

@dataclass
class AudioPipelineContext:
    """Holds state and data passed between audio pipeline stages."""
    source: str
    output_dir: Path
    is_video: bool = True
    audio_path: Optional[Path] = None
    transcript_segments: Optional[List[Dict[str, Any]]] = None
    whisper_model_name: str = "tiny"
    segment_duration: int = 300
    ai_client: Optional[AIClient] = None
    options: Optional[ProcessingOptions] = None
    _whisper_model: Optional[Any] = None

    def __post_init__(self):
        """Initialize lists."""
        if self.transcript_segments is None:
            self.transcript_segments = []

    @property
    def model(self):
        """Lazy loading of Whisper model."""
        if self._whisper_model is None:
            try:
                logger.info(f"Loading Whisper model: {self.whisper_model_name}")
                self._whisper_model = whisper.load_model(self.whisper_model_name)
                logger.info(f"Successfully loaded Whisper model: {self.whisper_model_name}")
            except Exception as e:
                logger.exception(f"Failed to load Whisper model '{self.whisper_model_name}': {str(e)}")
                raise RuntimeError(f"Failed to initialize Whisper model: {str(e)}")
        return self._whisper_model

class AudioDownloader(PipelineStage):
    """Downloads audio from source (AudioVideo Compression Toolkit URL or local file)."""
    def process(self, context: AudioPipelineContext) -> AudioPipelineContext:
        self.log_stage_start()
        try:
            if context.is_video:
                # Always handle metadata first, regardless of existing content
                metadata_handler = VideoMetadataHandler(context.output_dir)
                if not metadata_handler.exists():
                    metadata = metadata_handler.extract_from_url(context.source)
                    metadata_handler.save(metadata)
                
                # Check for existing files
                base_filename = "audio"  # For audio files
                video_filename = "video"  # For video files
                
                existing_audio = list(context.output_dir.glob(f"{base_filename}.mp3"))
                existing_video = list(context.output_dir.glob(f"{video_filename}.mp4"))
                
                if existing_audio and existing_video:
                    logger.info(f"SKIPPING DOWNLOAD: Found existing files at {existing_audio[0]} and {existing_video[0]}")
                    context.audio_path = existing_audio[0]
                    return context

                # Ensure output directory exists
                context.output_dir.mkdir(parents=True, exist_ok=True)
                
                # Configure yt-dlp options
                ydl_opts = {
                    'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',  # Best video+audio quality
                    'postprocessors': [{
                        'key': 'FFmpegExtractAudio',
                        'preferredcodec': 'mp3',
                        'preferredquality': '192',
                    }],
                    'paths': {
                        'home': str(context.output_dir)
                    },
                    'outtmpl': {
                        'default': video_filename + '.%(ext)s',  # Video output
                    },
                    'keepvideo': True,  # Keep the video file
                    'writethumbnail': True,  # Also download thumbnail
                    'quiet': False,  # Enable output for debugging
                    'no_warnings': False,  # Show warnings
                    'verbose': True,  # Show more details
                }

                # Download using yt-dlp
                logger.info(f"NO EXISTING FILES: Downloading from: {context.source}")
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([context.source])
                
                # Find the downloaded files
                logger.debug(f"Looking for files in: {context.output_dir}")
                all_files = list(context.output_dir.glob("*"))
                logger.debug(f"All files in directory: {[f.name for f in all_files]}")
                
                # Look for mp3 file
                audio_files = list(context.output_dir.glob("video.mp3"))  # Audio is extracted from video file
                video_files = list(context.output_dir.glob("video.mp4"))
                
                if not audio_files:
                    raise RuntimeError("Failed to find downloaded audio file")
                if not video_files:
                    raise RuntimeError("Failed to find downloaded video file")
                
                # Rename the audio file to match our convention
                audio_files[0].rename(context.output_dir / f"{base_filename}.mp3")
                context.audio_path = context.output_dir / f"{base_filename}.mp3"
                
                # Clean up intermediate files
                for f in context.output_dir.glob("*.f*.mp4"):
                    f.unlink()
                for f in context.output_dir.glob("*.f*.m4a"):
                    f.unlink()
                for f in context.output_dir.glob("*.temp.mp4"):
                    f.unlink()
                
                logger.debug(f"Found audio file: {context.audio_path}")
                logger.debug(f"Found video file: {video_files[0]}")
                
            else:
                # For direct audio files, verify and copy to temp directory
                source_path = Path(context.source)
                if not source_path.exists():
                    raise FileNotFoundError(f"Audio file not found: {source_path}")
                    
                # Copy to output directory
                context.output_dir.mkdir(parents=True, exist_ok=True)
                context.audio_path = context.output_dir / source_path.name
                with open(source_path, 'rb') as src, open(context.audio_path, 'wb') as dst:
                    dst.write(src.read())
                
            logger.info(f"Successfully processed audio to: {context.audio_path}")
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception("Audio download/copy failed")
            raise

class AudioTranscriber(PipelineStage):
    """Transcribes audio using Whisper."""

    def validate_dependencies(self, context: AudioPipelineContext) -> bool:
        # Check if transcript already exists
        transcript_path = context.output_dir / 'transcript.txt'
        if transcript_path.exists() and not context.options.overwrite:
            logger.info(f"SKIPPING TRANSCRIPTION: Found existing transcript at {transcript_path}")
            return False
        logger.info("TRANSCRIPTION NEEDED: No existing transcript or overwrite enabled")
        return context.audio_path is not None and context.audio_path.exists()

    def process(self, context: AudioPipelineContext) -> AudioPipelineContext:
        self.log_stage_start()
        try:
            # Check if transcript already exists
            transcript_path = context.output_dir / 'transcript.txt'
            if transcript_path.exists() and not context.options.overwrite:
                logger.info(f"SKIPPING TRANSCRIPTION: Using existing transcript from {transcript_path}")
                return context

            logger.info("STARTING TRANSCRIPTION: No existing transcript found or overwrite enabled")
            audio_file = str(context.audio_path)
            logger.info(f"Transcribing audio file: {audio_file}")
            
            # Verify file exists and is readable
            if not os.path.exists(audio_file):
                raise FileNotFoundError(f"Audio file not found: {audio_file}")
            
            if not os.access(audio_file, os.R_OK):
                raise PermissionError(f"No read permission for audio file: {audio_file}")
                
            # Get file size
            file_size = os.path.getsize(audio_file)
            logger.debug(f"Audio file size: {file_size} bytes")
            
            if file_size == 0:
                raise ValueError(f"Audio file is empty: {audio_file}")
            
            # Copy file to temp location to prevent file lock issues
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_audio = os.path.join(temp_dir, os.path.basename(audio_file))
                logger.debug(f"Copying audio file to temp location: {temp_audio}")
                with open(audio_file, 'rb') as src, open(temp_audio, 'wb') as dst:
                    dst.write(src.read())
                
                # Attempt transcription
                result = context.model.transcribe(
                    temp_audio,
                    word_timestamps=True
                )
            
            if not result or 'segments' not in result:
                raise RuntimeError("Transcription failed: No segments in result")
                
            context.transcript_segments = result["segments"]
            logger.info("Successfully transcribed audio")
            logger.debug(f"Number of segments: {len(context.transcript_segments)}")
            
            # Save transcript
            transcript_path = context.output_dir / 'transcript.txt'
            with open(transcript_path, 'w') as f:
                for segment in context.transcript_segments:
                    f.write(f"[{timedelta(seconds=segment['start'])}] {segment['text']}\n")
            
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception("Audio transcription failed")
            raise

class AudioExtractor(ContentExtractor):
    """Manages the audio processing pipeline while maintaining ContentExtractor compatibility."""
    
    def __init__(self, whisper_model: str = "tiny", segment_duration: int = 300, ai_client: AIClient = None):
        self.whisper_model = whisper_model
        self.segment_duration = segment_duration
        self.ai_client = ai_client
        
        # Define pipeline stages
        self.stages = [
            AudioDownloader(),
            AudioTranscriber()
        ]
    
    def _run_pipeline_stages(self, stages: List[PipelineStage], context: AudioPipelineContext) -> AudioPipelineContext:
        """Run specified pipeline stages."""
        for stage in stages:
            if stage.validate_dependencies(context):
                context = stage.process(context)
            else:
                msg = f"Dependencies not met for {stage.__class__.__name__}"
                logger.error(msg)
                raise RuntimeError(msg)
        return context
    
    def process_with_options(self, source: str, output_dir: str, options: ProcessingOptions, is_video: bool = True) -> Dict[str, Any]:
        """Process audio with specified options."""
        try:
            results = {}
            logger.info("=== Starting Audio Processing Pipeline ===")
            logger.info(f"Source: {source}")
            logger.info(f"Output directory: {output_dir}")
            logger.info(f"Is video: {is_video}")
            logger.info(f"Overwrite enabled: {options.overwrite}")
            
            # Initialize context
            context = AudioPipelineContext(
                source=source,
                output_dir=Path(output_dir),
                is_video=is_video,
                whisper_model_name=self.whisper_model,
                segment_duration=self.segment_duration,
                ai_client=self.ai_client,
                options=options
            )
            
            # Check for existing transcript
            transcript_path = Path(output_dir) / 'transcript.txt'
            if transcript_path.exists():
                logger.info(f"Found existing transcript at {transcript_path}")
                if not options.overwrite:
                    logger.info("Using existing transcript (overwrite=False)")
                    results['transcript_path'] = str(transcript_path)
                else:
                    logger.info("Overwrite enabled - will recreate transcript")
            else:
                logger.info("No existing transcript found - will create new one")
            
            logger.info("=== Checking Pipeline Stages ===")
            # Run pipeline stages based on options
            if options.mp3_download:
                logger.info("MP3 download requested")
                context = self._run_pipeline_stages([AudioDownloader()], context)
                results['audio_path'] = str(context.audio_path)
            else:
                # Always run AudioDownloader for metadata even if mp3_download is False
                context = self._run_pipeline_stages([AudioDownloader()], context)
            
            if options.transcript and (not transcript_path.exists() or options.overwrite):
                logger.info("Transcript requested and needs to be created")
                # Run full pipeline if we haven't downloaded audio yet
                if not context.audio_path:
                    context = self._run_pipeline_stages([AudioDownloader()], context)
                context = self._run_pipeline_stages([AudioTranscriber()], context)
                results['transcript_path'] = str(transcript_path)
            
            return results
            
        except Exception as e:
            logger.exception("Audio processing failed")
            raise
