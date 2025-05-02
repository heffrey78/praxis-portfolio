import os
import tempfile
import subprocess
from typing import Optional
import logging
from ..plugin_base import PluginBase
from src.core.context import PipelineContext

logger = logging.getLogger(__name__)

class NanoEditorPlugin(PluginBase):
    """Plugin for editing text content using the nano editor."""

    requirements = ["commit_message"]
    outputs = ["commit_message"]
    INPUT_TYPES = {"commit_message"}
    OUTPUT_TYPES = {"commit_message"}
    TYPE_DESCRIPTIONS = {
        "commit_message": "Edited commit message from nano editor"
    }

    COMMIT_MESSAGE_TEMPLATE = """

# Write your commit message above this line.
# Lines starting with '#' will be ignored.
#
# Guidelines for a good commit message:
# 1. Start with a short summary (50 chars or less)
# 2. Follow with a blank line
# 3. Add detailed description if needed
# 4. Use present tense ("Add feature" not "Added feature")
#
# Changes to be committed:
{diff_summary}
"""

    async def run(self, context: PipelineContext) -> None:
        """Run the nano editor plugin."""
        self.validate_requirements(context)
        commit_message = context["commit_message"]

        # Get git diff summary
        diff_summary = await self._get_git_diff_summary()
        
        # Prepare the full text with template
        full_text = commit_message + self.COMMIT_MESSAGE_TEMPLATE.format(
            diff_summary=diff_summary
        )

        # Create temporary file
        edited_text = await self._edit_in_nano(full_text)
        if edited_text is not None:
            # Store the result in commit_message
            context["commit_message"] = edited_text
        else:
            # If editing failed, return original text
            logger.warning("Nano editing failed, using original text")
            context["commit_message"] = commit_message

    async def _get_git_diff_summary(self) -> str:
        """Get a summary of files being committed."""
        try:
            process = subprocess.Popen(
                ['git', 'diff', '--cached', '--name-only'],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            stdout, stderr = process.communicate()
            
            if process.returncode == 0:
                files = stdout.decode('utf-8').strip().split('\n')
                return '\n'.join(f'#     {file}' for file in files if file)
            else:
                logger.error(f"Failed to get git diff: {stderr.decode('utf-8')}")
                return '#     (Failed to get file list)'
        except Exception as e:
            logger.error(f"Error getting git diff: {e}")
            return '#     (Error getting file list)'

    async def _edit_in_nano(self, text: str) -> Optional[str]:
        """Open text in nano editor and return edited content."""
        try:
            # Create temporary file with .txt extension
            with tempfile.NamedTemporaryFile(mode='w+', suffix='.txt', delete=False) as temp_file:
                temp_path = temp_file.name
                # Write initial text
                temp_file.write(text)
                temp_file.flush()

            try:
                # Open nano with the temp file
                process = subprocess.Popen(['nano', temp_path])
                process.wait()

                # Read the edited content
                with open(temp_path, 'r') as file:
                    content = file.read()

                # Find the first comment line
                lines = content.split('\n')
                message_lines = []
                for line in lines:
                    if line.strip().startswith('#'):
                        break
                    message_lines.append(line)

                # Remove trailing empty lines
                while message_lines and not message_lines[-1].strip():
                    message_lines.pop()

                if not message_lines:
                    logger.warning("No content found before comment section")
                    return None

                return '\n'.join(message_lines)

            finally:
                # Clean up temp file
                try:
                    os.unlink(temp_path)
                except Exception as e:
                    logger.error(f"Failed to remove temporary file {temp_path}: {e}")

        except Exception as e:
            logger.error(f"Error during nano editing: {e}")
            return None