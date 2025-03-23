from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass, field
import os
import json
import whisper
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
import logging
import time
from pathlib import Path
from src.core.artifact_manager import ArtifactManager
import asyncio

logger = logging.getLogger(__name__)

# Domain types
@dataclass
class TranscribeConfig:
    audio_path: Union[str, Path]
    output_dir: Union[str, Path]
    model: str = "tiny"
    language: Optional[str] = None

@dataclass
class Segment:
    start: float
    end: float
    text: str

@dataclass
class TranscribeResult:
    text: str  # Plain text without timestamps
    timestamped_text: str  # Text with timestamps
    segments: List[Dict[str, Any]]
    transcript_path: str
    segments_path: str
    metadata: Dict[str, Any] = field(default_factory=dict)

def format_timestamp(seconds: float) -> str:
    """Format timestamp in HH:MM:SS format."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"

# Pure functions for transcription
async def create_mock_transcript(config: TranscribeConfig) -> TranscribeResult:
    """Create a mock transcript for testing."""
    text = f"This is a mock transcript for {Path(config.audio_path).name}"
    segments = [
        {"start": 0, "end": 10, "text": "This is a mock segment"},
        {"start": 10, "end": 20, "text": "This is another mock segment"}
    ]
    
    transcript_path = str(Path(config.output_dir) / "transcript.txt")
    segments_path = str(Path(config.output_dir) / "segments.json")
    
    metadata = {
        "source": "mock",
        "model": config.model,
        "language": config.language,
        "duration": 20.0
    }
    
    return TranscribeResult(
        text=text,
        timestamped_text=text,
        segments=segments,
        transcript_path=transcript_path,
        segments_path=segments_path,
        metadata=metadata
    )

def transcribe_audio_data(config: TranscribeConfig, model: Any) -> TranscribeResult:
    """Transcribe audio using Whisper model."""
    output_dir = Path(config.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    transcript_path = output_dir / "transcript.txt"
    segments_path = output_dir / "segments.json"

    # Run transcription
    result = model.transcribe(str(config.audio_path))
    
    # Convert Whisper segments to our format
    segments = [
        {
            "start": segment["start"],
            "end": segment["end"],
            "text": segment["text"]
        }
        for segment in result["segments"]
    ]
    
    # Format transcript with timestamps
    transcript_lines = []
    plain_lines = []
    for segment in segments:
        timestamp = format_timestamp(segment["start"])
        transcript_lines.append(f"[{timestamp}] {segment['text']}")
        plain_lines.append(segment["text"])
    
    timestamped_text = "\n".join(transcript_lines)
    plain_text = "\n".join(plain_lines)
    
    # Save transcript and segments
    transcript_path.write_text(timestamped_text)
    segments_path.write_text(json.dumps(segments, indent=2))
    
    return TranscribeResult(
        text=plain_text,
        timestamped_text=timestamped_text,
        segments=segments,
        transcript_path=str(transcript_path),
        segments_path=str(segments_path),
        metadata={
            "source": "whisper",
            "model": config.model,
            "language": config.language,
            "duration": result.get("duration", 0.0)
        }
    )

def update_context(result: TranscribeResult) -> Dict[str, Any]:
    """Update context with transcription results."""
    return {
        "transcript": result.text,
        "timestamped_text": result.timestamped_text,
        "segments": result.segments,
        "transcript_path": result.transcript_path,
        "segments_path": result.segments_path,
        "metadata": result.metadata
    }

@dataclass
class AudioTranscribePluginConfig:
    model: str = "tiny"  # Use base model by default
    language: Optional[str] = None
    mock_mode: bool = False

    @classmethod
    def from_dict(cls, config: Optional[Dict[str, Any]] = None) -> 'AudioTranscribePluginConfig':
        if config is None:
            config = {}
        return cls(
            model=config.get("model", "base"),  # Use base model by default
            language=config.get("language"),
            mock_mode=config.get("mock_mode", False)
        )

class AudioTranscribePlugin(PluginBase):
    """Plugin for transcribing audio files using Whisper.
    
    Requirements:
        - audio_path: Path to the audio file
        
    Outputs:
        - transcript: Plain transcribed text without timestamps
        - timestamped_text: Transcribed text with timestamps
        - segments: List of timed segments
        - transcript_path: Path to the transcript file
        - segments_path: Path to the segments file
        - metadata: Additional metadata about the transcription
        
    Config Options:
        - model: Whisper model to use (default: "whisper-1")
        - language: Optional language code
        - mock_mode: If True, returns mock transcript (default: False)
    """
    
    requirements = ["audio_path"]
    outputs = ["transcript", "timestamped_text", "segments", "transcript_path", "segments_path", "metadata"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"audio_path"}  # Audio file to transcribe
    OUTPUT_TYPES = {"transcript", "timestamped_text", "segments", "metadata"}  # Produces transcript and metadata
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "audio_path": "Path to audio file",
        "transcript": "Plain transcribed text without timestamps",
        "timestamped_text": "Transcribed text with timestamps",
        "segments": "List of timed segments",
        "metadata": "Additional metadata about the transcription"
    }

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ) -> None:
        super().__init__(artifact_manager, config, provider_manager)
        self.cfg = AudioTranscribePluginConfig.from_dict(config)
        self._whisper_model = None

    @property
    def model(self) -> Any:
        """Lazy load Whisper model."""
        if self._whisper_model is None:
            try:
                logger.info(f"Loading Whisper model: {self.cfg.model}")
                self._whisper_model = whisper.load_model(self.cfg.model)
            except Exception as e:
                logger.exception(f"Failed to load Whisper model '{self.cfg.model}': {str(e)}")
                raise RuntimeError(f"Failed to initialize Whisper model: {str(e)}")
        return self._whisper_model

    async def run(self, context: PipelineContext) -> None:
        """Run the audio transcribe plugin."""
        self.validate_requirements(context)

        config = TranscribeConfig(
            audio_path=context["audio_path"],
            output_dir=context.artifacts_dir,
            model=self.cfg.model,
            language=self.cfg.language
        )

        try:
            logger.info(f"Transcribing audio file: {config.audio_path}")
            
            # Log progress updates
            logger.info("Transcription 0% - Starting transcription")
            
            if self.cfg.mock_mode:
                result = await self.create_mock_transcript(config)
            else:
                # Update progress before starting the potentially long-running process
                logger.info("Transcription 10% - Loading audio and model")
                
                # This runs in a background thread to avoid blocking event loop
                result = await self.process_audio(context, config)
                
                # Update progress after transcription completed
                logger.info("Transcription 90% - Transcription completed, saving results")
            
            # Update context with results
            context.update({
                "transcript": result.text,
                "timestamped_text": result.timestamped_text,
                "segments": result.segments,
                "transcript_path": str(result.transcript_path),
                "segments_path": str(result.segments_path),
                "metadata": result.metadata
            })
            
            # Save metadata artifact
            await context.save_artifact(
                "transcription_metadata.json",
                json.dumps(result.metadata, indent=2)
            )
            
            # Final progress update
            logger.info("Transcription 100% - Transcription processing complete")
            
            logger.info(f"Audio transcription completed successfully: {result.transcript_path}")
            
        except Exception as e:
            logger.error(f"Failed to transcribe audio: {str(e)}")
            raise

    async def create_mock_transcript(self, config: TranscribeConfig) -> TranscribeResult:
        """Create a mock transcript for testing."""
        text = f"This is a mock transcript for {Path(config.audio_path).name}"
        segments = [
            {"start": 0, "end": 10, "text": "This is a mock segment"},
            {"start": 10, "end": 20, "text": "This is another mock segment"}
        ]
        
        transcript_path = str(Path(config.output_dir) / "transcript.txt")
        segments_path = str(Path(config.output_dir) / "segments.json")
        
        metadata = {
            "source": "mock",
            "model": config.model,
            "language": config.language,
            "duration": 20.0
        }
        
        return TranscribeResult(
            text=text,
            timestamped_text=text,
            segments=segments,
            transcript_path=transcript_path,
            segments_path=segments_path,
            metadata=metadata
        )

    async def process_audio(self, context: PipelineContext, config: TranscribeConfig) -> TranscribeResult:
        """Process audio file using Whisper."""
        try:
            # Load model
            model = self.model
            
            # Run transcription in a separate thread to prevent blocking the event loop
            logger.info("Starting audio transcription in background thread")
            result = await asyncio.to_thread(transcribe_audio_data, config, model)
            logger.info("Audio transcription completed in background thread")
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to process audio: {str(e)}")
            raise
