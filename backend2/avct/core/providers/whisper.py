"""Whisper transcription service implementation."""

import asyncio
import os
from typing import Dict, List, Optional
import whisper

from .base import TranscriptionService
from .errors import (
    InvalidRequestError,
    ServiceUnavailableError,
    ModelNotFoundError
)
from .utils import with_retries, RateLimiter


class WhisperTranscriptionService(TranscriptionService):
    """Local Whisper-based transcription service."""
    
    def __init__(self, config: Optional[Dict] = None):
        super().__init__(config)
        config = config or {}
        self._model = None
        self._model_name = config.get("model", "base")
        self._supported_formats = [
            "mp3", "mp4", "mpeg", "mpga", "m4a", "wav", "webm"
        ]
        
        # Initialize rate limiter - default to 10 RPM to manage system resources
        rpm = config.get("rate_limit_rpm", 10)
        self.rate_limiter = RateLimiter(
            rate=rpm / 60,  # Convert RPM to RPS
            capacity=rpm,   # Burst capacity = 1 minute worth
        )

    @with_retries()
    async def transcribe(self, audio_file: str, **params) -> Dict:
        """Transcribe audio using Whisper.
        
        Args:
            audio_file: Path to the audio file
            **params: Additional parameters like language, task, etc.
            
        Returns:
            Dict containing the transcription response
            
        Raises:
            Various ProviderError subclasses based on the error type
        """
        if not os.path.exists(audio_file):
            raise InvalidRequestError(
                f"Audio file not found: {audio_file}",
                provider="whisper"
            )
            
        file_ext = audio_file.split('.')[-1].lower()
        if file_ext not in self.supported_formats:
            raise InvalidRequestError(
                f"Unsupported audio format: {file_ext}. "
                f"Supported formats: {', '.join(self.supported_formats)}",
                provider="whisper"
            )

        # Apply rate limiting
        wait_time = await self.rate_limiter.acquire()
        if wait_time > 0:
            await asyncio.sleep(wait_time)

        try:
            # Load model on first use
            if self._model is None:
                try:
                    self._model = whisper.load_model(self._model_name)
                except Exception as e:
                    if "model not found" in str(e).lower():
                        raise ModelNotFoundError(
                            f"Whisper model '{self._model_name}' not found",
                            provider="whisper",
                            model=self._model_name
                        )
                    raise ServiceUnavailableError(
                        f"Failed to load Whisper model: {str(e)}",
                        provider="whisper"
                    )
            
            # Extract parameters
            language = params.pop("language", None)
            task = params.pop("task", "transcribe")
            
            # Run transcription
            result = self._model.transcribe(
                audio_file,
                language=language,
                task=task,
                **params
            )
            
            return {
                "text": result["text"],
                "segments": result["segments"],
                "language": result["language"]
            }
            
        except (ModelNotFoundError, InvalidRequestError, ServiceUnavailableError):
            raise
            
        except Exception as e:
            raise ServiceUnavailableError(
                f"Whisper transcription failed: {str(e)}",
                provider="whisper"
            ) from e

    @property
    def supported_formats(self) -> List[str]:
        """List of supported audio formats."""
        return self._supported_formats.copy()
