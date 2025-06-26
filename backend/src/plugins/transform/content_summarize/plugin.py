import logging
import time
from pathlib import Path

from src.core.context import PipelineContext
from src.plugins.plugin_base import PluginBase
from src.plugins.transform.content_summarize.models import (
    ContentSummarizeConfig,
    ContentSummarizeInput,
    ContentSummarizeOutput,
)
from src.plugins.transform.content_summarize.types import SummarizeConfig
from src.plugins.transform.content_summarize.utils import (
    create_mock_summary,
    process_content,
    save_artifacts,
    update_context,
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
    InputModel = ContentSummarizeInput
    OutputModel = ContentSummarizeOutput
    ConfigModel = ContentSummarizeConfig

    async def run(self, context: PipelineContext) -> ContentSummarizeOutput:
        """Run the content summarization plugin."""
        self.validate_requirements(context)

        input_text = context.get("text", "")
        logger.info(
            f"ContentSummarizePlugin: Effective config (self.cfg): {self.cfg.model_dump_json(indent=2) if isinstance(self.cfg, ContentSummarizeConfig) else str(self.cfg)}"
        )
        logger.info(
            f"ContentSummarizePlugin: Input text (first 200 chars): '{input_text[:200]}{'...' if len(input_text) > 200 else ''}'"
        )

        try:
            logger.info("Starting content summarization...")

            # Get config values using the new get_config method
            temperature = self.get_config("temperature", 0.3)
            max_themes = self.get_config("max_themes", 5)
            model = self.get_config("model")
            mock_mode = self.get_config("mock_mode", False)

            # Get artifacts directory - handle both context types
            if hasattr(context, "artifacts_dir"):
                # PipelineContext has artifacts_dir
                output_dir = str(context.artifacts_dir)
            elif hasattr(context, "artifact_manager"):
                # ExecutionContext has artifact_manager
                task_dir = context.artifact_manager.get_task_dir(context.task_id)
                output_dir = str(task_dir)
            else:
                # Fallback
                output_dir = str(Path.cwd() / "artifacts" / context.task_id)

            config = SummarizeConfig(
                text=input_text,
                output_dir=output_dir,
                temperature=temperature,
                max_themes=max_themes,
                model=model,
            )

            # Process content
            start_time = time.time()
            if mock_mode:
                result = await create_mock_summary(config)
            else:
                result = await process_content(context, config, self)
            processing_time = time.time() - start_time

            logger.info(
                f"ContentSummarizePlugin: Generated result before saving: {result}"
            )

            # Update context with results
            result_data = update_context(result)

            # Handle different context types
            if hasattr(context, "update"):
                # PipelineContext has update method
                context.update(result_data)
            else:
                # ExecutionContext uses dict-like interface
                for key, value in result_data.items():
                    context[key] = value

            # Save artifacts - only if context supports it
            if hasattr(context, "save_artifact"):
                await save_artifacts(context, result)
            else:
                # For ExecutionContext, we'd need to use artifact_manager directly
                # Skip for now as the output is already in the context
                logger.debug("Skipping artifact saving for ExecutionContext")

            logger.info(
                f"Content summarization completed in {processing_time:.2f} seconds"
            )

            # Return the output model
            return ContentSummarizeOutput(
                summary=result.summary,
                key_points=result.key_points,
                themes=result.themes,
                metadata=result.metadata,
            )

            # Results are already set in context by update_context(result)
            # The framework will handle output model creation from context

        except Exception as e:
            logger.error(f"Content summarization failed: {str(e)}")
            raise
