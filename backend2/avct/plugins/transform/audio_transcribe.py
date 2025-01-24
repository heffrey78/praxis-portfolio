from typing import Dict, Any, List, Optional, Protocol
from dataclasses import dataclass, field
import os
import json
import whisper
from pathlib import Path
from ..plugin_base import PluginBase
from avct.context import AVCTContext
from avct.openai_client import OpenAIClient
import logging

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
def create_mock_transcript(config: TranscribeConfig) -> TranscribeResult:
    """Create a mock transcript for testing."""
    transcript = "This is a mock transcript for testing purposes."
    segments = [
        Segment(start=0.0, end=2.0, text="This is"),
        Segment(start=2.0, end=4.0, text="a mock transcript"),
        Segment(start=4.0, end=6.0, text="for testing purposes.")
    ]
    
    transcript_path = f"{config.output_dir}/transcript.txt"
    segments_path = f"{config.output_dir}/segments.json"
    
    return TranscribeResult(
        transcript=transcript,
        segments=segments,
        transcript_path=transcript_path,
        segments_path=segments_path
    )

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
    
    return TranscribeResult(
        transcript=result["text"],
        segments=segments,
        transcript_path=transcript_path,
        segments_path=segments_path
    )

def update_context(result: TranscribeResult) -> Dict[str, str]:
    """Update context with transcription results."""
    return {
        "transcript_path": result.transcript_path,
        "segments_path": result.segments_path
    }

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

    def __init__(
        self,
        openai_client=None,
        artifact_manager=None,
        config=None,
        whisper_model: str = "tiny",
        mock_mode: bool = False
    ):
        super().__init__()
        self.whisper_model_name = whisper_model
        self._whisper_model = None
        self.mock_mode = mock_mode
        self.artifact_manager = artifact_manager
        self.config = config
        
        if config:
            self.mock_mode = config.get("mock_mode", False)
            self.whisper_model_name = config.get("whisper_model_name", self.whisper_model_name)

    @property
    def model(self):
        """Lazy load Whisper model."""
        if self._whisper_model is None:
            try:
                logger.info(f"Loading Whisper model: {self.whisper_model_name}")
                self._whisper_model = whisper.load_model(self.whisper_model_name)
            except Exception as e:
                logger.exception(f"Failed to load Whisper model '{self.whisper_model_name}': {str(e)}")
                raise RuntimeError(f"Failed to initialize Whisper model: {str(e)}")
        return self._whisper_model

    async def run(self, context: AVCTContext) -> None:
        if "audio_path" not in context:
            raise ValueError("No audio file found")

        config = TranscribeConfig(
            audio_path=context["audio_path"],
            output_dir=context.artifacts_dir,
            model_name=self.whisper_model_name
        )

        try:
            logger.info("Starting transcription...")
            result = (
                create_mock_transcript(config) if self.mock_mode
                else transcribe_audio_data(config, self.model)
            )

            # Update context with results
            context.update(update_context(result))

            # Save artifacts
            context.save_artifact("transcript.txt", result.transcript)
            context.save_artifact(
                "segments.json",
                json.dumps([{"start": s.start, "end": s.end, "text": s.text} for s in result.segments], indent=2)
            )
            logger.info("Transcription completed successfully")

        except Exception as e:
            logger.error(f"Transcription failed: {str(e)}")
            raise
