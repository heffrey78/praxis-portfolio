from typing import Dict, Any, Optional
import json
import whisper
import logging
import asyncio

from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager
from pathlib import Path

from src.plugins.transform.audio_transcribe.models import (
    AudioTranscribeInput,
    AudioTranscribeOutput,
    AudioTranscribeConfig
)
from src.plugins.transform.audio_transcribe.types import TranscribeConfig, TranscribeResult
from src.plugins.transform.audio_transcribe.transcriber import (
    create_mock_transcript,
    transcribe_audio_data
)

logger = logging.getLogger(__name__)

class AudioTranscribePlugin(PluginBase):
    """Plugin for transcribing audio files using Whisper."""
    
    # Use declarative models
    input = AudioTranscribeInput
    output = AudioTranscribeOutput
    config = AudioTranscribeConfig

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ) -> None:
        super().__init__(artifact_manager, config, provider_manager)
        self._whisper_model = None

    @property
    def model(self) -> Any:
        """Lazy load Whisper model."""
        if self._whisper_model is None:
            try:
                model_name = getattr(self.cfg, "model", "tiny")
                logger.info(f"Loading Whisper model: {model_name}")
                self._whisper_model = whisper.load_model(model_name)
            except Exception as e:
                model_name = getattr(self.cfg, "model", "tiny")
                logger.exception(f"Failed to load Whisper model '{model_name}': {str(e)}")
                raise RuntimeError(f"Failed to initialize Whisper model: {str(e)}")
        return self._whisper_model

    async def run(self, context: PipelineContext) -> None:
        """Run the audio transcribe plugin."""
        self.validate_requirements(context)

        # Get configuration values with fallbacks
        model_name = getattr(self.cfg, "model", "tiny")
        language = getattr(self.cfg, "language", None)
        mock_mode = getattr(self.cfg, "mock_mode", False)

        config = TranscribeConfig(
            audio_path=context["audio_path"],
            output_dir=context.artifacts_dir,
            model=model_name,
            language=language
        )

        try:
            logger.info(f"Transcribing audio file: {config.audio_path}")
            
            # Log progress updates
            logger.info("Transcription 0% - Starting transcription")
            
            if mock_mode:
                result = await create_mock_transcript(config)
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