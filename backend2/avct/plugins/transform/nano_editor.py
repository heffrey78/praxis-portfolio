import os
import tempfile
import subprocess
from typing import Optional
import logging
from ..plugin_base import PluginBase
from avct.core.context import AVCTContext

logger = logging.getLogger(__name__)

class NanoEditorPlugin(PluginBase):
    """Plugin for editing text content using the nano editor."""
    
    requirements = ["commit_message"]
    outputs = ["edited_text"]
    INPUT_TYPES = {"text"}
    OUTPUT_TYPES = {"text"}
    TYPE_DESCRIPTIONS = {
        "text": "Text content to edit in nano editor"
    }

    async def run(self, context: AVCTContext) -> None:
        """Run the nano editor plugin."""
        self.validate_requirements(context)
        input_text = context["commit_message"]

        # Create temporary file
        edited_text = await self._edit_in_nano(input_text)
        if edited_text is not None:
            context["edited_text"] = edited_text
        else:
            # If editing failed, return original text
            logger.warning("Nano editing failed, using original text")
            context["edited_text"] = input_text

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
                    edited_text = file.read()

                return edited_text

            finally:
                # Clean up temp file
                try:
                    os.unlink(temp_path)
                except Exception as e:
                    logger.error(f"Failed to remove temporary file {temp_path}: {e}")

        except Exception as e:
            logger.error(f"Error during nano editing: {e}")
            return None
