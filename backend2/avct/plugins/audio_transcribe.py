from typing import Dict, Any, List
import json
import whisper
import logging
from datetime import timedelta
from ..plugin_base import PluginBase
from ..context import AVCTContext
from ..openai_client import OpenAIClient

logger = logging.getLogger(__name__)

class AudioTranscribePlugin(PluginBase):
    requirements = ["audio_path"]
    outputs = ["transcript", "segments"]

    def __init__(self, openai_client: OpenAIClient, whisper_model: str = "tiny"):
        self.openai_client = openai_client
        self.whisper_model_name = whisper_model
        self._whisper_model = None
        self.logger = logging.getLogger(__name__)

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

    def format_timestamp(self, seconds: float) -> str:
        """Format timestamp with consistent microsecond padding."""
        timestamp = str(timedelta(seconds=seconds))
        if '.' not in timestamp:
            timestamp += '.000000'
        else:
            ts, ms = timestamp.split('.')
            timestamp = f"{ts}.{ms.ljust(6, '0')}"
        return timestamp

    async def run(self, context: AVCTContext) -> None:
        self.validate_requirements(context)
        
        # Get audio path from context
        audio_path = context.get("audio_path")
        if not audio_path:
            raise ValueError("No audio file found")

        # Transcribe audio
        try:
            logger.info("Starting transcription...")
            result = self.model.transcribe(
                audio_path,
                word_timestamps=True
            )
            
            if not result or 'segments' not in result:
                raise RuntimeError("Transcription failed: No segments in result")

            # Format transcript
            transcript_lines = []
            segments = []
            for segment in result["segments"]:
                timestamp = self.format_timestamp(segment['start'])
                transcript_lines.append(f"[{timestamp}] {segment['text']}")
                
                segments.append({
                    "start": segment['start'],
                    "end": segment['end'],
                    "text": segment['text']
                })

            # Save results to context
            context["transcript"] = "\n".join(transcript_lines)
            context["segments"] = segments
            
            # Save artifacts
            context.save_artifact("transcript.txt", context["transcript"])
            context.save_artifact("segments.json", json.dumps(segments, indent=2))
            
            logger.info("Transcription completed successfully")
            
        except Exception as e:
            logger.error(f"Transcription failed: {str(e)}")
            raise
