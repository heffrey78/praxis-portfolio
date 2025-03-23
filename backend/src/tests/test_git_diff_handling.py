import pytest
from src.core.context import PipelineContext
from src.plugins.source.git_diff_handling import GitDiffHandlingPlugin
from unittest.mock import patch

@pytest.mark.asyncio
async def test_git_diff_handling(container):
    # Mock subprocess.run to return a mock git diff
    with patch("subprocess.run") as mock_run:
        mock_run.return_value.returncode = 0
        mock_run.return_value.stdout = "Mock git diff"

        # Create plugin instance
        plugin = GitDiffHandlingPlugin()

        # Create context with container's artifact manager
        context = PipelineContext(
            task_id="test_task",
            artifact_manager=container.get_artifact_manager()
        )

        # Run plugin
        await plugin.run(context)

        # Assert git diff is retrieved
        assert context["git_diff"] == "Mock git diff"
        mock_run.assert_called_once_with(
            ["git", "diff", "--staged"],
            capture_output=True,
            text=True
        )
