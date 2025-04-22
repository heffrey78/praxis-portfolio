from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
import os
import json
import logging
from pathlib import Path
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager

logger = logging.getLogger(__name__)

@dataclass
class MergeConfig:
    transcripts: List[Dict[str, Any]]
    output_dir: str
    separator: str = "\n\n---\n\n"  # Separator between transcripts

@dataclass
class MergeResult:
    transcript: str
    transcript_path: str
    metadata: Dict[str, Any] = field(default_factory=dict)

def format_transcript_section(transcript: Dict[str, Any], index: int) -> str:
    """Format a single transcript section with header."""
    header = f"[Part {index + 1}]"
    if "audio_file" in transcript:
        header += f" Source: {os.path.basename(transcript['audio_file'])}"
    
    return f"{header}\n\n{transcript['text']}"

def merge_transcripts(config: MergeConfig) -> MergeResult:
    """Merge multiple transcripts into a single document."""
    # Sort transcripts by index to maintain order
    sorted_transcripts = sorted(
        config.transcripts,
        key=lambda t: t.get("index", 0)
    )
    
    # Format each transcript section
    formatted_sections = [
        format_transcript_section(t, i)
        for i, t in enumerate(sorted_transcripts)
    ]
    
    # Join sections with separator
    combined_text = config.separator.join(formatted_sections)
    
    # Save combined transcript
    output_path = os.path.join(config.output_dir, "combined_transcript.txt")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(combined_text)
    
    # Create metadata
    metadata = {
        "num_transcripts": len(sorted_transcripts),
        "sources": [
            {
                "index": t.get("index", i),
                "source": os.path.basename(t.get("audio_file", f"part_{i}")),
                "transcript_path": t.get("transcript_path", "")
            }
            for i, t in enumerate(sorted_transcripts)
        ]
    }
    
    return MergeResult(
        transcript=combined_text,
        transcript_path=output_path,
        metadata=metadata
    )

def update_context(result: MergeResult) -> Dict[str, Any]:
    """Update context with merge results."""
    return {
        "transcript": result.transcript,
        "transcript_path": result.transcript_path,
        "merge_metadata": result.metadata
    }

@dataclass
class TranscriptsMergePluginConfig:
    separator: str = "\n\n---\n\n"
    additional_transcripts: List[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, config: Optional[Dict[str, Any]] = None) -> 'TranscriptsMergePluginConfig':
        if config is None:
            config = {}
        return cls(
            separator=config.get("separator", "\n\n---\n\n"),
            additional_transcripts=config.get("additional_transcripts", [])
        )

class TranscriptsMergePlugin(PluginBase):
    """Plugin for merging multiple transcripts into a single document.
    
    Requirements:
        - transcripts: List of transcript dictionaries or file paths, each containing:
            - text: The transcript text
            - index: (optional) Order index
            - audio_file: (optional) Source audio file path
            - transcript_path: (optional) Path to individual transcript file
        
    Outputs:
        - transcript: Combined transcript text
        - transcript_path: Path to the combined transcript file
        - merge_metadata: Dictionary containing merge information
        
    Config Options:
        - separator: Text to use between transcript sections (default: "\n\n---\n\n")
    """
    
    requirements = ["transcripts"]
    outputs = ["transcript", "transcript_path", "merge_metadata"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"transcripts"}  # List of transcripts to merge
    OUTPUT_TYPES = {"transcript", "merge_metadata"}  # Produces merged transcript and metadata
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "transcripts": "List of transcripts to merge",
        "transcript": "Combined transcript text",
        "merge_metadata": "Information about the merge operation"
    }

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ):
        super().__init__(artifact_manager, config, provider_manager)
        self.cfg = TranscriptsMergePluginConfig.from_dict(config)
    
    def _load_transcript_from_path(self, path: Path, index: int) -> Dict[str, Any]:
        """Load transcript from a file path."""
        with open(path, 'r', encoding='utf-8') as f:
            text = f.read()
        return {
            "text": text,
            "index": index,
            "transcript_path": str(path)
        }
    
    async def run(self, context: PipelineContext) -> None:
        """Run the transcript merge plugin."""
        self.validate_requirements(context)
        
        # Handle both file paths and transcript dictionaries
        input_transcripts = context["transcripts"]
        if isinstance(input_transcripts, (str, Path)):
            # Single file path
            input_transcripts = [Path(input_transcripts)]
        elif isinstance(input_transcripts, list):
            # List of paths or dictionaries
            input_transcripts = [
                Path(t) if isinstance(t, (str, Path)) else t
                for t in input_transcripts
            ]
        else:
            raise ValueError("Input 'transcripts' must be a file path or list of file paths/transcript dictionaries")
            
        # Check if transcript list is empty after processing
        if not input_transcripts:
            raise ValueError("No transcripts provided")

        # Add additional transcripts from config
        for path in self.cfg.additional_transcripts:
            input_transcripts.append(Path(path))

        # Convert file paths to transcript dictionaries
        processed_transcripts = []
        for i, t in enumerate(input_transcripts):
            if isinstance(t, Path):
                processed_transcripts.append(self._load_transcript_from_path(t, i))
            else:
                # Assume it's already a dict
                processed_transcripts.append(t)
        
        try:
            logger.info(f"Starting merge of {len(processed_transcripts)} transcripts")
            
            config = MergeConfig(
                transcripts=processed_transcripts,
                output_dir=context.artifacts_dir,
                separator=self.cfg.separator
            )
            
            result = merge_transcripts(config)
            
            # Update context with results
            context.update(update_context(result))
            
            # Save merged transcript as text
            await context.save_artifact(
                "merged_transcript.txt",
                result.transcript,
                subdir="text"
            )
            
            # Save metadata as JSON
            await context.save_artifact(
                "merge_metadata.json",
                json.dumps(result.metadata, indent=2),
                subdir="json"
            )
            
            logger.info(f"Successfully merged {len(result.metadata['sources'])} transcripts into {result.transcript_path}")
            
        except Exception as e:
            logger.error(f"Failed to merge transcripts: {str(e)}", exc_info=True)
            raise RuntimeError(f"Transcript merge failed: {str(e)}") 