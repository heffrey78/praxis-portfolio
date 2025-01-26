"""Whisper transcription service implementation."""

import os
from typing import Dict, List, Optional
import whisper

from .base import TranscriptionService


class WhisperTranscriptionService(TranscriptionService):
    """Local Whisper-based transcription service."""
    
    def __init__(self, config: Optional[Dict] = None):
        super().__init__(config)
        self._model = None
        self._model_name = config.get("model", "base")
        self._supported_formats = [
            "mp3", "mp4", "mpeg", "mpga", "m4a", "wav", "webm"
        ]

    async def transcribe(self, audio_file: str, **params) -> Dict:
        """Transcribe audio using Whisper.
        
        Args:
            audio_file: Path to the audio file
            **params: Additional parameters like language, task, etc.
            
        Returns:
            Dict containing the transcription response
            
        Raises:
            ValueError: If file format not supported or transcription fails
            FileNotFoundError: If audio file doesn't exist
        """
        if not os.path.exists(audio_file):
            raise FileNotFoundError(f"Audio file not found: {audio_file}")
            
        file_ext = audio_file.split('.')[-1].lower()
        if file_ext not in self.supported_formats:
            raise ValueError(
                f"Unsupported audio format: {file_ext}. "
                f"Supported formats: {', '.join(self.supported_formats)}"
            )

        try:
            # Load model on first use
            if self._model is None:
                self._model = whisper.load_model(self._model_name)
            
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
            
        except Exception as e:
            raise ValueError(f"Whisper transcription failed: {str(e)}") from e

    @property
    def supported_formats(self) -> List[str]:
        """List of supported audio formats."""
        return self._supported_formats.copy()
