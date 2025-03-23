import subprocess
import logging
import tempfile
import os
from typing import Optional
from ..plugin_base import PluginBase
from src.core.context import PipelineContext

logger = logging.getLogger(__name__)

class CommitConfirmationPlugin(PluginBase):
    """Plugin for confirming and executing git commits."""
    
    requirements = ["commit_message"]
    outputs = ["commit_confirmed", "commit_result"]
    INPUT_TYPES = {"commit_message"}
    OUTPUT_TYPES = {"confirmation", "result"}
    TYPE_DESCRIPTIONS = {
        "commit_message": "The commit message to use for the git commit",
        "confirmation": "Boolean indicating whether the commit was confirmed by user",
        "result": "Result message from the git commit operation"
    }

    async def run(self, context: PipelineContext) -> None:
        """Run the commit confirmation process."""
        self.validate_requirements(context)
        commit_message = context["commit_message"]

        # Show the commit message and get confirmation
        print("\nCommit Message:")
        print("-" * 50)
        print(commit_message)
        print("-" * 50)
        
        confirmation = input("\nDo you want to commit with this message? (y/N): ").lower()
        context["commit_confirmed"] = confirmation == 'y'

        if context["commit_confirmed"]:
            result = await self._execute_commit(commit_message)
            context["commit_result"] = result
        else:
            context["commit_result"] = "Commit cancelled by user"

    async def _execute_commit(self, message: str) -> str:
        """Execute the git commit command."""
        try:
            # Create temporary file for commit message
            with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as temp_file:
                temp_path = temp_file.name
                # Write commit message to file
                temp_file.write(message)
                temp_file.flush()

            try:
                # Use git commit with file containing message
                process = subprocess.Popen(
                    ['git', 'commit', '-F', temp_path],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
                stdout, stderr = process.communicate()
            finally:
                # Clean up temp file
                try:
                    os.unlink(temp_path)
                except Exception as e:
                    logger.error(f"Failed to remove temporary commit message file: {e}")
            
            if process.returncode == 0:
                result = stdout.decode('utf-8').strip()
                logger.info(f"Commit successful: {result}")
                return f"Commit successful: {result}"
            else:
                error = stderr.decode('utf-8').strip()
                logger.error(f"Commit failed: {error}")
                return f"Commit failed: {error}"

        except Exception as e:
            error_msg = f"Error executing git commit: {str(e)}"
            logger.error(error_msg)
            return error_msg
