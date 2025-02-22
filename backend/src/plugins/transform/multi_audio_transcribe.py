from typing import Dict, Any, List
from dataclasses import dataclass, field
import os
import json
import logging
import whisper
from src.plugins.plugin_base import PluginBase
from src.core.context import PraxisContext

logger = logging.getLogger(__name__)

@dataclass(frozen=True)
class TranscribeConfig:
    audio_paths: List[str]
    output_dir: str
    model_name: str = "base"

@dataclass
class TranscribeResult:
    partial_transcripts: List[Dict[str, Any]]
    metadata: Dict[str, Any] = field(default_factory=dict)

def transcribe_audio(audio_path: str, model: Any) -> Dict[str, Any]:
    """Transcribe a single audio file using Whisper."""
    try:
        result = model.transcribe(audio_path)
        return {
            "text": result["text"],
            "audio_file": audio_path,
            "segments": result.get("segments", [])
        }
    except Exception as e:
        logger.error(f"Failed to transcribe {audio_path}: {str(e)}")
        raise RuntimeError(f"Transcription failed for {audio_path}: {str(e)}")

def process_multiple_audio_files(config: TranscribeConfig) -> TranscribeResult:
    """Process multiple audio files and generate transcripts."""
    model = whisper.load_model(config.model_name)
    partial_results = []
    
    for i, audio_path in enumerate(config.audio_paths):
        # Transcribe audio
        transcript = transcribe_audio(audio_path, model)
        
        # Save individual transcript
        transcript_path = os.path.join(config.output_dir, f"transcript_{i}.txt")
        with open(transcript_path, "w", encoding="utf-8") as f:
            f.write(transcript["text"])
            
        partial_results.append({
            **transcript,
            "index": i,
            "transcript_path": transcript_path
        })
    
    metadata = {
        "processed_files": len(config.audio_paths),
        "model": config.model_name,
        "transcripts": partial_results
    }
    
    return TranscribeResult(
        partial_transcripts=partial_results,
        metadata=metadata
    )

def update_context(result: TranscribeResult) -> Dict[str, Any]:
    """Create context updates from transcription result."""
    return {
        "partial_transcripts": result.partial_transcripts,
        "transcription_metadata": result.metadata
    }

@dataclass
class MultiAudioTranscribePluginConfig:
    model_name: str = "base"

class MultiAudioTranscribePlugin(PluginBase):
    """Plugin for transcribing multiple audio files.
    
    Requirements:
        - audio_paths: List of paths to audio files to transcribe
        
    Outputs:
        - partial_transcripts: List of transcription results for each audio file
        - transcription_metadata: Dictionary containing metadata for all processed files
        
    Config Options:
        - model_name: Name of the Whisper model to use (default: "base")
    """
    
    requirements = ["audio_paths"]
    outputs = ["partial_transcripts", "transcription_metadata"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"audio_files"}  # List of audio files to transcribe
    OUTPUT_TYPES = {"transcripts", "transcription_metadata"}  # Produces transcripts and metadata
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "audio_files": "List of audio files to transcribe",
        "transcripts": "List of text transcripts",
        "transcription_metadata": "Metadata about the transcription process"
    }

    def __init__(
        self,
        artifact_manager=None,
        config: Dict[str, Any] = None,
        provider_manager = None
    ):
        super().__init__(artifact_manager, config, provider_manager=provider_manager)
        config = config or {}
        self.cfg = MultiAudioTranscribePluginConfig(
            model_name=config.get("model_name", "base")
        )
    
    async def run(self, context: PraxisContext) -> None:
        """Run the multi-audio transcription plugin."""
        self.validate_requirements(context)
        
        # Validate audio paths is not empty
        if not context["audio_paths"]:
            raise ValueError("No audio paths provided")
        
        try:
            logger.info(f"Starting transcription for {len(context['audio_paths'])} audio files")
            
            config = TranscribeConfig(
                audio_paths=context["audio_paths"],
                output_dir=context.artifacts_dir,
                model_name=self.cfg.model_name
            )
            
            result = process_multiple_audio_files(config)
            
            # Update context with results
            context.update(update_context(result))
            
            # Save metadata
            await context.save_artifact(
                "multi_transcription_metadata.json",
                json.dumps(result.metadata, indent=2)
            )
            
            logger.info(f"Successfully transcribed {len(result.partial_transcripts)} audio files")
            
        except Exception as e:
            logger.error(f"Failed to process audio files: {str(e)}", exc_info=True)
            raise RuntimeError(f"Multi-audio transcription failed: {str(e)}") 