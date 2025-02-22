from typing import Dict, Any, List, Protocol
from dataclasses import dataclass, field
import os
import json
import whisper
from src.plugins.plugin_base import PluginBase
from src.core.context import PraxisContext
import logging
import time

logger = logging.getLogger(__name__)

# Domain types
@dataclass(frozen=True)
class TranscribeConfig:
    audio_path: str
    output_dir: str
    model_name: str = 'base'

@dataclass
class Segment:
    start: float
    end: float
    text: str

@dataclass
class TranscribeResult:
    transcript: str
    segments: List[Segment]
    transcript_path: str
    segments_path: str
    metadata: Dict[str, Any] = field(default_factory=dict)

# Protocol for transcribers
class AudioTranscriber(Protocol):
    def transcribe(self, config: TranscribeConfig) -> TranscribeResult: ...

def format_timestamp(seconds: float) -> str:
    """Format timestamp in HH:MM:SS format."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"

# Pure functions for transcription
async def create_mock_transcript(config: TranscribeConfig) -> TranscribeResult:
    """Create a mock transcript for testing."""
    transcript = {
        "text": "This is a mock transcript for testing purposes. It contains multiple sentences to simulate real transcription output.",
        "segments": [
            {
                "id": 0,
                "start": 0.0,
                "end": 5.0,
                "text": "This is a mock transcript",
                "words": [{"word": "mock", "start": 2.0, "end": 2.5, "confidence": 0.98}]
            },
            {
                "id": 1,
                "start": 5.0,
                "end": 10.0,
                "text": "for testing purposes.",
                "words": [{"word": "testing", "start": 6.0, "end": 6.5, "confidence": 0.95}]
            }
        ],
        "language": "en",
        "metadata": {
            "source": "mock",
            "timestamp": time.time(),
            "model": config.model,
            "audio_path": config.audio_path
        }
    }
    
    return TranscribeResult(transcript)

def transcribe_audio_data(config: TranscribeConfig, model) -> TranscribeResult:
    """Transcribe audio using Whisper model."""
    os.makedirs(config.output_dir, exist_ok=True)
    transcript_path = os.path.join(config.output_dir, "transcript.txt")
    segments_path = os.path.join(config.output_dir, "segments.json")

    # Run transcription
    result = model.transcribe(config.audio_path)
    
    # Convert Whisper segments to our format
    segments = [
        Segment(
            start=segment["start"],
            end=segment["end"],
            text=segment["text"]
        )
        for segment in result["segments"]
    ]
    
    # Format transcript with timestamps
    transcript_lines = []
    for segment in segments:
        # Format timestamp as [HH:MM:SS.XXXXXX]
        hours = int(segment.start // 3600)
        minutes = int((segment.start % 3600) // 60)
        seconds = int(segment.start % 60)
        microseconds = int((segment.start % 1) * 1000000)
        timestamp = f"[{hours:02d}:{minutes:02d}:{seconds:02d}.{microseconds:06d}]"
        
        # Add timestamped line to transcript
        transcript_lines.append(f"{timestamp} {segment.text}")
    
    # Join lines into full transcript
    transcript = "\n".join(transcript_lines)
    
    return TranscribeResult(
        transcript=transcript,
        segments=segments,
        transcript_path=transcript_path,
        segments_path=segments_path
    )

def update_context(result: TranscribeResult) -> Dict[str, str]:
    """Update context with transcription results."""
    return {
        "transcript": result.transcript,
        "transcript_path": result.transcript_path,
        "segments_path": result.segments_path
    }

@dataclass
class AudioTranscribePluginConfig:
    whisper_model_name: str = "tiny"
    mock_mode: bool = False

class AudioTranscribePlugin(PluginBase):
    """Plugin for transcribing audio files using Whisper.
    
    Requirements:
        - audio_path: Path to the audio file to transcribe
        
    Outputs:
        - transcript_path: Path to the saved transcript text file
        - segments_path: Path to the saved segments JSON file containing timestamps
        
    Config Options:
        - whisper_model_name: Name of the Whisper model to use (default: "tiny")
        - mock_mode: If True, returns mock transcription instead of processing (default: False)
    """
    
    requirements = ["audio_path"]
    outputs = ["transcript_path", "segments_path"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"audio_file"}  # Audio file to transcribe
    OUTPUT_TYPES = {"transcript", "segments"}  # Produces transcript and timestamped segments
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "audio_file": "Single audio file to transcribe",
        "transcript": "Full text transcript of the audio",
        "segments": "Timestamped segments of the transcript"
    }

    def __init__(
        self,
        artifact_manager=None,
        config: Dict[str, Any] = None,
        provider_manager = None
    ):
        super().__init__(artifact_manager, config, provider_manager=provider_manager)
        config = config or {}
        self.cfg = AudioTranscribePluginConfig(
            whisper_model_name=config.get("whisper_model_name", "tiny"),
            mock_mode=config.get("mock_mode", False)
        )
        self._whisper_model = None

    @property
    def model(self):
        """Lazy load Whisper model."""
        if self._whisper_model is None:
            try:
                logger.info(f"Loading Whisper model: {self.cfg.whisper_model_name}")
                self._whisper_model = whisper.load_model(self.cfg.whisper_model_name)
            except Exception as e:
                logger.exception(f"Failed to load Whisper model '{self.cfg.whisper_model_name}': {str(e)}")
                raise RuntimeError(f"Failed to initialize Whisper model: {str(e)}")
        return self._whisper_model

    async def run(self, context: PraxisContext) -> None:
        self.validate_requirements(context)

        config = TranscribeConfig(
            audio_path=context["audio_path"],
            output_dir=context.artifacts_dir,
            model_name=self.cfg.whisper_model_name
        )

        try:
            logger.info("Starting transcription...")
            result = (
                await create_mock_transcript(config) if self.cfg.mock_mode
                else transcribe_audio_data(config, self.model)
            )

            # Update context with results
            context.update(update_context(result))

            # Save transcript text
            await context.save_artifact("transcript.txt", result.transcript, "text")
            
            # Save segments as JSON
            await context.save_artifact(
                "segments.json",
                json.dumps([{
                    "start": s.start,
                    "end": s.end,
                    "text": s.text
                } for s in result.segments], indent=2),
                "json"
            )

            # Load transcript into context for downstream stages
            context["transcript"] = result.transcript
            
            logger.info("Transcription completed successfully")

        except Exception as e:
            logger.error(f"Transcription failed: {str(e)}")
            raise
