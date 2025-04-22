from typing import Dict, Any, Optional
from dataclasses import dataclass
import os
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
import logging

from src.core.artifact_manager import ArtifactManager

logger = logging.getLogger(__name__)

# Domain types
@dataclass(frozen=True)
class LoadConfig:
    file_path: str
    output_dir: str

async def create_mock_transcript(config: LoadConfig) -> str:
    """Create a mock transcript for testing."""
    return """[00:00:00.000000] This is a mock transcript for testing purposes.
[00:00:05.000000] It contains multiple lines to simulate a real transcript.
[00:00:10.000000] Each line has a timestamp to match real transcript format."""

def load_transcript_file(config: LoadConfig) -> str:
    """Load transcript file and return text."""
    if not os.path.exists(config.file_path):
        raise FileNotFoundError(f"Transcript file not found: {config.file_path}")
        
    try:
        with open(config.file_path, 'r') as f:
            lines = [line.rstrip() for line in f if line.rstrip()]
        return "\n".join(lines)
            
    except Exception as e:
        logger.error(f"Failed to load transcript: {str(e)}")
        raise

def update_context(transcript: str, transcript_path: str) -> Dict[str, str]:
    """Update context with loaded transcript."""
    return {
        "transcript": transcript,
        "transcript_path": transcript_path
    }

@dataclass
class LoadTranscriptPluginConfig:
    mock_mode: bool = False

class LoadTranscriptPlugin(PluginBase):
    """Plugin for loading transcript files.
    
    Requirements:
        - file_path: Path to the transcript file to load
        
    Outputs:
        - transcript: Full text of the transcript
        - transcript_path: Path to the saved transcript file
        
    Config Options:
        - mock_mode: If True, returns mock transcript instead of loading file (default: False)
    """
    
    requirements = ["file_path"]
    outputs = ["transcript", "transcript_path"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"file_path"}
    OUTPUT_TYPES = {"transcript"}
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "file_path": "Transcript file to load",
        "transcript": "Full text transcript"
    }

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ):
        super().__init__(artifact_manager=artifact_manager, config=config, provider_manager=provider_manager)
        self.cfg = LoadTranscriptPluginConfig(
            mock_mode=self._config.get("mock_mode", False)
        )

    async def run(self, context: PipelineContext) -> None:
        self.validate_requirements(context)

        config = LoadConfig(
            file_path=context["file_path"],
            output_dir=context.artifacts_dir
        )

        try:
            logger.info(f"Loading transcript from {config.file_path}...")
            transcript = (
                await create_mock_transcript(config) if self.cfg.mock_mode
                else load_transcript_file(config)
            )

            # Save transcript as artifact
            transcript_path = os.path.join(config.output_dir, "transcript.txt")
            await context.save_artifact("transcript.txt", transcript, subdir="text")

            # Update context directly
            context["transcript"] = transcript
            context["transcript_path"] = transcript_path
            
            logger.info("Transcript loaded successfully")

        except Exception as e:
            logger.error(f"Failed to load transcript: {str(e)}")
            raise
