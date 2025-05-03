from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
import subprocess

class GitDiffHandlingPlugin(PluginBase):
    requirements = []
    outputs = ["git_diff"]
    INPUT_TYPES = set()
    OUTPUT_TYPES = {"git_diff"}
    TYPE_DESCRIPTIONS = {
        "git_diff": "The diff of the staged changes in the git repository."
    }

    async def run(self, context: PipelineContext) -> None:
        # Execute git command to get staged diffs
        # First try to get staged changes
        result = subprocess.run(
            ["git", "diff", "--staged"],
            capture_output=True,
            text=True
        )
        
        if result.returncode != 0:
            raise RuntimeError(f"Git diff command failed: {result.stderr}")
            
        # If no staged changes, get unstaged changes
        if not result.stdout:
            result = subprocess.run(
                ["git", "diff"],
                capture_output=True, 
                text=True
            )
            
            if result.returncode != 0:
                raise RuntimeError(f"Git diff command failed: {result.stderr}")
        context["git_diff"] = result.stdout
