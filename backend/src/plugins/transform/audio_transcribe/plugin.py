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

    async def run(self, inputs: AudioTranscribeInput, context: PipelineContext) -> AudioTranscribeOutput:
        """Run the audio transcribe plugin."""
        self.validate_requirements(context)

        # Get configuration values with fallbacks
        model_name = getattr(self.cfg, "model", "tiny")
        language = getattr(self.cfg, "language", None)
        mock_mode = getattr(self.cfg, "mock_mode", False)

        config = TranscribeConfig(
            audio_path=inputs.audio_path,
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
            transcript_to_update = result.text
            logger.debug(f"AudioTranscribePlugin: Preparing to update context with transcript of length {len(transcript_to_update)}.")
            logger.debug(f"AudioTranscribePlugin: Transcript start: {transcript_to_update[:100]}...")
            logger.debug(f"AudioTranscribePlugin: Transcript end: ...{transcript_to_update[-100:]}")
            context.update({
                "transcript": transcript_to_update,
                "timestamped_transcript": result.timestamped_transcript,
                "segments": result.segments,
                "metadata": result.metadata
            })
            
            # Save artifacts using context
            await context.save_artifact(
                "transcript.txt", 
                result.text,
                subdir="text"
            )
            await context.save_artifact(
                "timestamped_transcript.txt",
                result.timestamped_transcript,
                subdir="text"
            )
            await context.save_artifact(
                "segments.json",
                json.dumps(result.segments, indent=2),
                subdir="json"
            )
            
            # Save metadata artifact
            await context.save_artifact(
                "transcription_metadata.json",
                json.dumps(result.metadata, indent=2)
            )
            
            # Final progress update
            logger.info("Transcription 100% - Transcription processing complete")
            
            logger.info(f"Audio transcription completed successfully: {result.transcript_path}")
            
            # Create and return an AudioTranscribeOutput model
            output = AudioTranscribeOutput(
                transcript=result.text,
                timestamped_transcript=result.timestamped_transcript,
                segments=result.segments,
                transcript_path=result.transcript_path,
                segments_path=result.segments_path or "",  # Ensure not None
                metadata=result.metadata
            )
            return output
            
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