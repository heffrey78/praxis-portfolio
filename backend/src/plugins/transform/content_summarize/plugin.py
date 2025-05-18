from typing import Dict, Any, Optional
import logging
import time

from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager

from src.plugins.transform.content_summarize.models import (
    ContentSummarizeInput,
    ContentSummarizeOutput,
    ContentSummarizeConfig,
    Theme
)
from src.plugins.transform.content_summarize.types import (
    SummarizeConfig,
    SummarizeResult
)
from src.plugins.transform.content_summarize.utils import (
    create_mock_summary,
    process_content,
    save_artifacts,
    update_context
)

logger = logging.getLogger(__name__)

class ContentSummarizePlugin(PluginBase):
    """Plugin for generating content summaries using AI.
    
    Requirements:
        - text: Text content to summarize
        
    Outputs:
        - summary: High-level summary of the content
        - key_points: List of key points
        - themes: List of identified themes
        - metadata: Additional metadata about the summarization
        
    Config Options:
        - temperature: Temperature for AI API calls (default: 0.3)
        - max_themes: Maximum number of themes to identify (default: 5)
        - mock_mode: If True, returns mock summary instead of processing (default: False)
    """
    
    # Declarative models
    input = ContentSummarizeInput
    output = ContentSummarizeOutput
    config = ContentSummarizeConfig

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ) -> None:
        super().__init__(artifact_manager, config, provider_manager)
        config = config or {}
        self.cfg = ContentSummarizeConfig(
            temperature=config.get("temperature", 0.3),
            max_themes=config.get("max_themes", 5),
            mock_mode=config.get("mock_mode", False),
            model=config.get("model", None)
        )

    async def run(self, inputs: ContentSummarizeInput, context: PipelineContext) -> ContentSummarizeOutput:
        """Run the content summarization plugin."""
        self.validate_requirements(context)
        
        input_text = inputs.text
        logger.info(f"ContentSummarizePlugin: Effective config (self.cfg): {self.cfg.model_dump_json(indent=2)}")
        logger.info(f"ContentSummarizePlugin: Input text (first 200 chars): '{input_text[:200]}{'...' if len(input_text) > 200 else ''}'")
        
        try:
            logger.info("Starting content summarization...")
            
            config = SummarizeConfig(
                text=input_text,
                output_dir=context.artifacts_dir,
                temperature=self.cfg.temperature,
                max_themes=self.cfg.max_themes,
                model=self.cfg.model
            )
            
            # Process content
            start_time = time.time()
            if self.cfg.mock_mode:
                result = await create_mock_summary(config)
            else:
                result = await process_content(context, config, self)
            processing_time = time.time() - start_time
            
            logger.info(f"ContentSummarizePlugin: Generated result before saving: {result}")
            
            # Update context with results
            context.update(update_context(result))
            
            # Save artifacts
            await save_artifacts(context, result)
            
            logger.info(f"Content summarization completed in {processing_time:.2f} seconds")
            
            # Create and return output model
            output = ContentSummarizeOutput(
                summary=result.summary,
                key_points=result.key_points,
                themes=result.themes,
                metadata=result.metadata
            )
            return output
            
        except Exception as e:
            logger.error(f"Content summarization failed: {str(e)}")
            raise 