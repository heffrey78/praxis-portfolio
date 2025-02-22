from typing import Dict, Any, List
from dataclasses import dataclass, field
import os
import json
import logging
from src.plugins.plugin_base import PluginBase
from src.core.context import PraxisContext

logger = logging.getLogger(__name__)

@dataclass(frozen=True)
class MergeConfig:
    partial_transcripts: List[Dict[str, Any]]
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
        config.partial_transcripts,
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

class TranscriptsMergePlugin(PluginBase):
    """Plugin for merging multiple transcripts into a single document.
    
    Requirements:
        - partial_transcripts: List of transcript dictionaries, each containing:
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
    
    requirements = ["partial_transcripts"]
    outputs = ["transcript", "transcript_path", "merge_metadata"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"transcripts"}  # List of transcripts to merge
    OUTPUT_TYPES = {"transcript", "merge_metadata"}  # Produces merged transcript and metadata
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "transcripts": "List of transcripts to combine",
        "transcript": "Single combined transcript",
        "merge_metadata": "Metadata about the merge process"
    }

    def __init__(
        self,
        artifact_manager=None,
        config: Dict[str, Any] = None,
        provider_manager = None
    ):
        super().__init__(artifact_manager, config, provider_manager=provider_manager)
        config = config or {}
        self.cfg = TranscriptsMergePluginConfig(
            separator=config.get("separator", "\n\n---\n\n")
        )
    
    async def run(self, context: PraxisContext) -> None:
        """Run the transcript merge plugin."""
        self.validate_requirements(context)
        
        # Validate partial_transcripts is not empty
        if not context["partial_transcripts"]:
            raise ValueError("No partial transcripts provided")
        
        try:
            logger.info(f"Starting merge of {len(context['partial_transcripts'])} transcripts")
            
            config = MergeConfig(
                partial_transcripts=context["partial_transcripts"],
                output_dir=context.artifacts_dir,
                separator=self.cfg.separator
            )
            
            result = merge_transcripts(config)
            
            # Update context with results
            context.update(update_context(result))
            
            # Save metadata
            # Save merged transcript as text
            await context.save_artifact(
                "merged_transcript.txt",
                result.transcript
            )
            
            # Save metadata as JSON
            await context.save_artifact(
                "merge_metadata.json",
                json.dumps(result.metadata, indent=2)
            )
            
            logger.info("Successfully merged transcripts")
            
        except Exception as e:
            logger.error(f"Failed to merge transcripts: {str(e)}", exc_info=True)
            raise RuntimeError(f"Transcript merge failed: {str(e)}") 