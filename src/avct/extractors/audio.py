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
            self.logger.info(f"SKIPPING TRANSCRIPTION: Found existing transcript at {transcript_path}")
            return False
        self.logger.info("TRANSCRIPTION NEEDED: No existing transcript or overwrite enabled")
        return context.audio_path is not None and context.audio_path.exists()

    def process(self, context: AudioPipelineContext) -> AudioPipelineContext:
        self.log_stage_start()
        try:
            # Get transcript from audio file
            result = context.model.transcribe(
                str(context.audio_path),
                word_timestamps=True
            )
            
            if not result or 'segments' not in result:
                raise RuntimeError("Transcription failed: No segments in result")
                
            context.transcript_segments = result["segments"]
            self.logger.info("Successfully transcribed audio")
            self.logger.debug(f"Number of segments: {len(context.transcript_segments)}")
            
            # Save transcript
            transcript_path = context.output_dir / 'transcript.txt'
            with open(transcript_path, 'w') as f:
                for segment in context.transcript_segments:
                    timestamp = str(timedelta(seconds=segment['start']))
                    if '.' not in timestamp:
                        timestamp += '.000000'
                    else:
                        ts, ms = timestamp.split('.')
                        timestamp = f"{ts}.{ms.ljust(6, '0')}"
                    f.write(f"[{timestamp}] {segment['text']}\n")
            
            self.log_stage_complete()
            return context
            
        except Exception as e:
            self.logger.exception("Audio transcription failed")
            raise

class AudioExtractor(ContentExtractor):
    """Manages the audio processing pipeline while maintaining ContentExtractor compatibility."""
    
    def __init__(self, whisper_model: str = "tiny", segment_duration: int = 300, ai_client: AIClient = None):
        super().__init__()
        self.whisper_model = whisper_model
        self.segment_duration = segment_duration
        self.ai_client = ai_client
        self._whisper_model = None
        self.logger = logging.getLogger(__name__)
        
        # Define pipeline stages
        self.stages = [
            AudioDownloader(),
            AudioTranscriber()
        ]
    
    @property
    def model(self):
        """Lazy loading of Whisper model."""
        if self._whisper_model is None:
            try:
                self.logger.info(f"Loading Whisper model: {self.whisper_model}")
                self._whisper_model = whisper.load_model(self.whisper_model)
                self.logger.info(f"Successfully loaded Whisper model: {self.whisper_model}")
            except Exception as e:
                self.logger.exception(f"Failed to load Whisper model '{self.whisper_model}': {str(e)}")
                raise RuntimeError(f"Failed to initialize Whisper model: {str(e)}")
        return self._whisper_model

    def _run_pipeline_stages(self, stages: List[PipelineStage], context: AudioPipelineContext) -> AudioPipelineContext:
        """Run specified pipeline stages."""
        for stage in stages:
            if stage.validate_dependencies(context):
                context = stage.process(context)
            else:
                msg = f"Dependencies not met for {stage.__class__.__name__}"
                self.logger.error(msg)
                raise RuntimeError(msg)
        return context

    def _format_timestamp(self, seconds: float) -> str:
        """Format timestamp with consistent microsecond padding."""
        timestamp = str(timedelta(seconds=seconds))
        if '.' not in timestamp:
            timestamp += '.000000'
        else:
            ts, ms = timestamp.split('.')
            timestamp = f"{ts}.{ms.ljust(6, '0')}"
        return f"[{timestamp}]"

    def _parse_timestamp(self, timestamp: str) -> float:
        """Convert timestamp string to seconds."""
        try:
            # Remove brackets if present
            timestamp = timestamp.strip('[]')
            
            # Split into time and microseconds
            if '.' in timestamp:
                time_part, _ = timestamp.split('.')
            else:
                time_part = timestamp
            
            # Split time into hours, minutes, seconds
            hours, minutes, seconds = map(float, time_part.split(':'))
            
            # Convert to total seconds
            return hours * 3600 + minutes * 60 + seconds
            
        except Exception as e:
            self.logger.error(f"Failed to parse timestamp {timestamp}: {str(e)}")
            raise

    def _transcribe_audio_file(self, audio_path: str) -> Dict[str, Any]:
        """Core audio transcription functionality using Whisper."""
        self.logger.info(f"Starting transcription of {audio_path}")
        
        try:
            # Transcribe audio
            self.logger.info("Starting Whisper transcription...")
            result = self.model.transcribe(
                audio_path,
                word_timestamps=True
            )
            
            if not result or 'segments' not in result:
                raise RuntimeError("Transcription failed: No segments in result")
            
            self.logger.info(f"Successfully transcribed audio with {len(result['segments'])} segments")
            return result
            
        except Exception as e:
            self.logger.error(f"Audio transcription failed: {str(e)}")
            raise

    def _format_transcript(self, segments: List[Dict[str, Any]]) -> str:
        """Format transcript segments with timestamps."""
        transcript_lines = []
        for segment in segments:
            timestamp = self._format_timestamp(segment['start'])
            transcript_lines.append(f"{timestamp} {segment['text']}")
        return '\n'.join(transcript_lines)

    def _transcribe_audio(self, audio_path: str) -> str:
        """Public method for audio transcription."""
        result = self._transcribe_audio_file(audio_path)
        return self._format_transcript(result["segments"])

    def _get_video_metadata(self, video_url: str) -> Dict[str, Any]:
        """Extract metadata from video URL."""
        self.logger.info(f"Extracting metadata from {video_url}")
        
        try:
            # Configure yt-dlp options for metadata extraction
            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'extract_flat': True
            }
            
            # Extract metadata
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(video_url, download=False)
            
            # Extract relevant fields
            metadata = {
                'title': info.get('title'),
                'description': info.get('description'),
                'duration': info.get('duration'),
                'view_count': info.get('view_count'),
                'like_count': info.get('like_count'),
                'channel': info.get('channel'),
                'channel_id': info.get('channel_id'),
                'upload_date': info.get('upload_date'),
                'tags': info.get('tags', []),
                'categories': info.get('categories', []),
                'thumbnail': info.get('thumbnail'),
                'webpage_url': info.get('webpage_url')
            }
            
            self.logger.info(f"Successfully extracted metadata for video: {metadata['title']}")
            return metadata
            
        except Exception as e:
            self.logger.error(f"Failed to extract video metadata: {str(e)}")
            raise

    def _download_audio(self, video_url: str, output_dir: str) -> str:
        """Download audio from video URL."""
        self.logger.info(f"Downloading audio from {video_url}")
        
        try:
            # Configure yt-dlp options
            ydl_opts = {
                'format': 'bestaudio/best',
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
                'paths': {
                    'home': output_dir
                },
                'outtmpl': {
                    'default': 'audio.%(ext)s'
                },
                'quiet': True,
                'no_warnings': True
            }
            
            # Download audio
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([video_url])
            
            audio_path = os.path.join(output_dir, 'audio.mp3')
            if not os.path.exists(audio_path):
                raise RuntimeError("Audio file not found after download")
            
            self.logger.info(f"Successfully downloaded audio to {audio_path}")
            return audio_path
            
        except Exception as e:
            self.logger.error(f"Failed to download audio: {str(e)}")
            raise

    def process_with_options(self, video_url: str, output_dir: str, options: ProcessingOptions) -> Dict[str, str]:
        """Process audio with specified options."""
        self.logger.info(f"=== Starting Audio Extractor with options ===")
        self.logger.info(f"Video URL: {video_url}")
        self.logger.info(f"Output directory: {output_dir}")
        self.logger.info(f"Options: {vars(options)}")
        
        results = {}
        try:
            # Create output directory if it doesn't exist
            os.makedirs(output_dir, exist_ok=True)
            
            # Process metadata first
            metadata_path = os.path.join(output_dir, 'video_metadata.json')
            if not os.path.exists(metadata_path) or options.overwrite:
                self.logger.info("=== Processing Video Metadata ===")
                metadata = self._get_video_metadata(video_url)
                with open(metadata_path, 'w') as f:
                    json.dump(metadata, f, indent=2)
                results['metadata_path'] = metadata_path
                self.logger.info(f"Saved metadata to {metadata_path}")
            else:
                self.logger.info("Using existing metadata")
                results['metadata_path'] = metadata_path
            
            # Download audio if needed
            audio_path = os.path.join(output_dir, 'audio.mp3')
            if options.mp3_download and (not os.path.exists(audio_path) or options.overwrite):
                self.logger.info("=== Downloading Audio ===")
                audio_path = self._download_audio(video_url, output_dir)
                self.logger.info(f"Downloaded audio to {audio_path}")
            
            # Process transcript if needed
            transcript_path = os.path.join(output_dir, 'transcript.txt')
            if options.transcript and (not os.path.exists(transcript_path) or options.overwrite):
                self.logger.info("=== Processing Transcript ===")
                self.logger.info("TRANSCRIPTION NEEDED: No existing transcript or overwrite enabled")
                
                # Check if we have audio file
                if not os.path.exists(audio_path):
                    self.logger.info("Downloading audio for transcription...")
                    audio_path = self._download_audio(video_url, output_dir)
                
                # Generate transcript
                result = self._transcribe_audio_file(audio_path)
                transcript = self._format_transcript(result["segments"])
                
                # Save transcript
                with open(transcript_path, 'w') as f:
                    f.write(transcript)
                results['transcript_path'] = transcript_path
                self.logger.info(f"Saved transcript to {transcript_path}")
                
                # Generate chapters if requested
                if options.chapters:
                    self.logger.info("=== Processing Chapters ===")
                    chapters_path = os.path.join(output_dir, 'chapters.json')
                    if not os.path.exists(chapters_path) or options.overwrite:
                        self.logger.info("Generating chapters from transcript...")
                        try:
                            chapters = self._generate_chapters(transcript)
                            if chapters:
                                with open(chapters_path, 'w') as f:
                                    json.dump(chapters, f, indent=2)
                                results['chapters_path'] = chapters_path
                                self.logger.info(f"Saved {len(chapters)} chapters to {chapters_path}")
                            else:
                                self.logger.error("No chapters were generated")
                        except Exception as e:
                            self.logger.error(f"Failed to generate chapters: {str(e)}")
                    else:
                        self.logger.info("Using existing chapters")
                        results['chapters_path'] = chapters_path
            else:
                self.logger.info("Using existing transcript")
                if os.path.exists(transcript_path):
                    results['transcript_path'] = transcript_path
            
            return results
            
        except Exception as e:
            self.logger.error(f"Audio processing failed: {str(e)}")
            raise
