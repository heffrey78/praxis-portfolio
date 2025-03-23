import logging
import os
import git
from typing import List, Dict, Optional, Any
from ..plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager

logger = logging.getLogger(__name__)

class DocumentationUpdaterPlugin(PluginBase):
    """Plugin for updating documentation files based on git diff."""

    requirements = ["git_diff"]
    inputs = ["git_diff"]
    outputs = ["documentation_updated"]
    INPUT_TYPES = {"git_diff"}
    OUTPUT_TYPES = {"confirmation"}
    TYPE_DESCRIPTIONS = {
        "git_diff": "The git diff showing staged changes",
        "confirmation": "Boolean indicating whether the documentation was updated"
    }

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict] = None,
        provider_manager: Optional[Any] = None
    ):
        """Initialize the plugin."""
        super().__init__(
            artifact_manager=artifact_manager,
            config=config,
            provider_manager=provider_manager
        )

    async def run(self, context: PipelineContext) -> None:
        """Run the documentation update process."""
        self.validate_requirements(context)

        git_diff = context["git_diff"]
        if not git_diff:
            logger.info("No git diff found, skipping documentation update.")
            context["documentation_updated"] = False
            return

        files_to_update = self.get_config("files_to_update")
        if not files_to_update:
            logger.warning("No files to update specified in the plugin configuration.")
            context["documentation_updated"] = False
            return

        logger.info(f"Updating documentation files: {files_to_update}")

        try:
            updated_files = await self._update_files(context, git_diff, files_to_update)
            context["documentation_updated"] = True
            logger.info(f"Successfully updated documentation files: {updated_files}")
        except Exception as e:
            logger.error(f"Error updating documentation files: {e}")
            context["documentation_updated"] = False

    async def _update_files(self, context: PipelineContext, git_diff: str, files: List[str]) -> List[str]:
        """Update the specified files using git diff and LLM."""
        updated_files = []
        
        for file_path in files:
            try:
                # Strip backend2/ prefix if present since we're already in that directory
                relative_path = file_path.replace("backend2/", "", 1)
                
                # Read the current file content
                if not os.path.exists(relative_path):
                    logger.warning(f"File does not exist: {file_path}")
                    continue

                with open(relative_path, 'r') as f:
                    current_content = f.read()

                # Get updated content from LLM
                updated_content = await self._get_updated_content(
                    context,
                    file_path,
                    current_content,
                    git_diff
                )

                if updated_content != current_content:
                    # Write the updated content back to the file
                    with open(relative_path, "w") as f:
                        f.write(updated_content)
                    updated_files.append(file_path)
                    logger.info(f"Successfully updated file: {file_path}")
                else:
                    logger.info(f"No changes needed for file: {file_path}")

            except Exception as e:
                logger.error(f"Error updating file {file_path}: {e}")
                raise

        return updated_files

    async def _get_updated_content(self, context: PipelineContext, file_path: str, current_content: str, git_diff: str) -> str:
        """Get updated content using OpenAI's chat completion."""
        prompt = self.get_config("prompt", "Update this documentation file based on the git changes.")
        
        messages = [
            {
                "role": "system",
                "content": (
                    "You are a documentation expert. Your task is to update documentation "
                    "files based on git changes while maintaining the existing format and style. "
                    "Focus on reflecting the actual code changes in the documentation."
                )
            },
            {
                "role": "user",
                "content": (
                    f"{prompt}\n\n"
                    f"File to update: {file_path}\n\n"
                    f"Git changes:\n{git_diff}\n\n"
                    f"Current content:\n{current_content}"
                )
            }
        ]

        try:
            response = await self.chat(context, messages, temperature=0.2, max_tokens=4000)
            return response["content"]
        except Exception as e:
            logger.error(f"Error getting chat completion: {e}")
            raise