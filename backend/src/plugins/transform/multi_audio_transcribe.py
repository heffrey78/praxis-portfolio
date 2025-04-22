from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
import os
import json
import logging
import whisper
from pathlib import Path
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager

logger = logging.getLogger(__name__)

@dataclass
class MultiTranscribeConfig:
    audio_files: List[str]
    output_dir: str
    model: str = "whisper-1"
    language: Optional[str] = None

@dataclass
class MultiTranscribeResult:
    transcripts: List[Dict[str, Any]]
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class MultiAudioTranscribePluginConfig:
    model: str = "whisper-1"
    language: Optional[str] = None
    mock_mode: bool = False

    @classmethod
    def from_dict(cls, config: Optional[Dict[str, Any]] = None) -> 'MultiAudioTranscribePluginConfig':
        if config is None:
            config = {}
        return cls(
            model=config.get("model", "whisper-1"),
            language=config.get("language"),
            mock_mode=config.get("mock_mode", False)
        )

def transcribe_audio(audio_path: str, model: Any) -> Dict[str, Any]:
    """Transcribe a single audio file using Whisper."""
    try:
        result = model.transcribe(audio_path)
        return {
            "transcript": result["transcript"],
            "audio_file": audio_path,
            "segments": result.get("segments", [])
        }
    except Exception as e:
        logger.error(f"Failed to transcribe {audio_path}: {str(e)}")
        raise RuntimeError(f"Transcription failed for {audio_path}: {str(e)}")

def process_multiple_audio_files(config: MultiTranscribeConfig) -> MultiTranscribeResult:
    """Process multiple audio files and generate transcripts."""
    model = whisper.load_model(config.model)
    partial_results = []
    
    for i, audio_path in enumerate(config.audio_files):
        # Transcribe audio
        transcript = transcribe_audio(audio_path, model)
        
        # Save individual transcript
        transcript_path = os.path.join(config.output_dir, f"transcript_{i}.txt")
        with open(transcript_path, "w", encoding="utf-8") as f:
            f.write(transcript["transcript"])
            
        partial_results.append({
            **transcript,
            "index": i,
            "transcript_path": transcript_path
        })
    
    metadata = {
        "processed_files": len(config.audio_files),
        "model": config.model,
        "language": config.language,
        "transcripts": partial_results
    }
    
    return MultiTranscribeResult(
        transcripts=partial_results,
        metadata=metadata
    )

def update_context(result: MultiTranscribeResult) -> Dict[str, Any]:
    """Create context updates from transcription result."""
    return {
        "transcripts": result.transcripts,
        "metadata": result.metadata
    }

class MultiAudioTranscribePlugin(PluginBase):
    """Plugin for transcribing multiple audio files.
    
    Requirements:
        - audio_files: List of paths to audio files
        
    Outputs:
        - transcripts: List of transcription results, each containing:
            - transcript: Transcribed transcript
            - audio_file: Source audio file path
            - segments: List of timed segments
        - metadata: Additional metadata about the transcription process
        
    Config Options:
        - model: Whisper model to use (default: "whisper-1")
        - language: Optional language code
        - mock_mode: If True, returns mock transcripts (default: False)
    """
    
    requirements = ["audio_files"]
    outputs = ["transcripts", "metadata"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"audio_files"}  # List of audio files to transcribe
    OUTPUT_TYPES = {"transcripts", "metadata"}  # Produces transcripts and metadata
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "audio_files": "List of audio files to transcribe",
        "transcripts": "List of transcription results",
        "metadata": "Additional metadata about the transcription process"
    }

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ) -> None:
        super().__init__(artifact_manager, config, provider_manager)
        self.cfg = MultiAudioTranscribePluginConfig.from_dict(config)

    async def run(self, context: PipelineContext) -> None:
        """Run the multi-audio transcription plugin."""
        # Check for required inputs - handle both 'audio_files' and 'audio_paths' for backward compatibility
        if "audio_files" in context:
            audio_files = context["audio_files"]
        elif "audio_paths" in context:
            # Support the audio_paths parameter for backward compatibility
            logger.debug("Using 'audio_paths' parameter (deprecated). Please use 'audio_files' in the future.")
            audio_files = context["audio_paths"]
        else:
            # Neither parameter exists, use standard validation to raise appropriate error
            self.validate_requirements(context)
            # This line should never be reached due to the validation error
            audio_files = []
        
        try:
            logger.info("Starting multi-audio transcription...")
            
            config = MultiTranscribeConfig(
                audio_files=audio_files,
                output_dir=context.artifacts_dir,
                model=self.cfg.model,
                language=self.cfg.language
            )
            
            # Process audio files
            if self.cfg.mock_mode:
                result = await self.create_mock_transcripts(config)
            else:
                result = await self.process_audio_files(context, config)
            
            # Update context with results
            context["transcripts"] = result.transcripts
            context["metadata"] = result.metadata
            
            # Save artifacts
            await context.save_artifact(
                "transcripts.json",
                json.dumps({
                    "transcripts": result.transcripts,
                    "metadata": result.metadata
                }, indent=2),
                subdir="json"
            )
            
            logger.info(f"Multi-audio transcription completed for {len(result.transcripts)} files")
            
        except Exception as e:
            logger.error(f"Multi-audio transcription failed: {str(e)}")
            raise

    async def create_mock_transcripts(self, config: MultiTranscribeConfig) -> MultiTranscribeResult:
        """Create mock transcripts for testing."""
        transcripts = []
        for audio_file in config.audio_files:
            transcripts.append({
                "transcript": f"Mock transcript for {Path(audio_file).name}",
                "audio_file": audio_file,
                "segments": [
                    {"start": 0, "end": 10, "transcript": "Mock segment 1"},
                    {"start": 10, "end": 20, "transcript": "Mock segment 2"}
                ]
            })
        
        metadata = {
            "source": "mock",
            "file_count": len(config.audio_files),
            "model": config.model,
            "language": config.language
        }
        
        return MultiTranscribeResult(transcripts=transcripts, metadata=metadata)

    async def process_audio_files(self, context: PipelineContext, config: MultiTranscribeConfig) -> MultiTranscribeResult:
        """Process multiple audio files for transcription."""
        transcripts = []
        errors = []
        
        for audio_file in config.audio_files:
            try:
                response = await self.chat(
                    context,
                    messages=[
                        {"role": "system", "content": "You are a precise audio transcriber. Return your response as a JSON object with 'transcript' and 'segments' fields."},
                        {"role": "user", "content": f"Please transcribe this audio file: {audio_file}"}
                    ],
                    temperature=0.3,
                    response_format={"type": "json_object"}
                )
                
                if not response or "content" not in response:
                    errors.append(f"No response for {audio_file}")
                    continue
                    
                result = json.loads(response["content"])
                transcripts.append({
                    "transcript": result.get("transcript", ""),
                    "audio_file": audio_file,
                    "segments": result.get("segments", [])
                })
                
            except Exception as e:
                logger.error(f"Failed to transcribe {audio_file}: {e}")
                errors.append(f"Error transcribing {audio_file}: {str(e)}")
        
        metadata = {
            "file_count": len(config.audio_files),
            "success_count": len(transcripts),
            "error_count": len(errors),
            "errors": errors,
            "model": config.model,
            "language": config.language
        }
        
        return MultiTranscribeResult(transcripts=transcripts, metadata=metadata) 