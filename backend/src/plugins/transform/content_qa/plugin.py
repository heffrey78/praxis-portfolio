from typing import Dict, Any, Optional, List
import logging
import time

from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager

from src.plugins.transform.content_qa.models import (
    ContentQAInput,
    ContentQAOutput,
    ContentQAConfig
)
from src.plugins.transform.content_qa.types import (
    QAConfig,
    QAResult
)
from src.plugins.transform.content_qa.utils import (
    create_mock_qa,
    process_content,
    save_artifacts,
    update_context
)

logger = logging.getLogger(__name__)

class ContentQAPlugin(PluginBase):
    """Plugin for generating quiz questions from content using OpenAI.
    
    Requirements:
        - transcript: Content to generate questions from
        - chapters: (Optional) List of content chapters, each containing:
            - title: Chapter title
            - text: Chapter content
            - start: Start time/index
        
    Outputs:
        - qa_pairs: List of generated questions, each containing:
            - type: "MULTIPLE_CHOICE" or "FREE_RESPONSE"
            - question: Question text
            - chapter_title: (Optional) Title of the source chapter
            - chapter_start: (Optional) Start time/index of the source chapter
            - options: List of answers (for multiple choice)
            - expectedAnswer: Expected response (for free response)
        
    Config Options:
        - temperature: Temperature for OpenAI API calls (default: 0.3)
        - mock_mode: If True, returns mock questions instead of processing (default: False)
    """
    
    # Declarative models
    input = ContentQAInput
    output = ContentQAOutput
    config = ContentQAConfig

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ):
        super().__init__(artifact_manager=artifact_manager, config=config, provider_manager=provider_manager)
        config = config or {}
        self.cfg = ContentQAConfig(
            temperature=config.get("temperature", 0.3),
            mock_mode=config.get("mock_mode", False)
        )

    async def run(self, context: PipelineContext) -> None:
        """Run the plugin to generate Q&A pairs from content."""
        self.validate_requirements(context)
        
        # Get transcript and chapters from context
        transcript = context["transcript"]
        chapters = context.get("chapters", None)
        
        config = QAConfig(
            transcript=transcript,
            chapters=chapters,
            output_dir=context.artifacts_dir,
            temperature=self.cfg.temperature
        )
        
        try:
            logger.info("Starting Q&A generation...")
            start_time = time.time()
            result = (
                await create_mock_qa(config) if self.cfg.mock_mode
                else await process_content(context, config, [])
            )
            processing_time = time.time() - start_time
            
            # Update context with results
            context.update(update_context(result))

            # Save artifacts
            await save_artifacts(context, result)
            
            logger.info(f"Generated {len(result.qa_pairs)} Q&A pairs in {processing_time:.2f} seconds")
            
        except Exception as e:
            logger.error(f"Q&A generation failed: {str(e)}")
            raise 