import pytest
from avct.core.context import AVCTContext
from avct.plugins.source.git_diff_handling import GitDiffHandlingPlugin
from unittest.mock import patch, MagicMock

@pytest.mark.asyncio
async def test_git_diff_handling():
    # Mock subprocess.run to return a mock git diff
    with patch("subprocess.run") as mock_run:
        mock_run.return_value.returncode = 0
        mock_run.return_value.stdout = "Mock git diff"

        # Create mock artifact manager
        mock_artifact_manager = MagicMock()
        mock_artifact_manager.get_task_dir.return_value = "/mock/task/dir"

        # Create plugin instance
        plugin = GitDiffHandlingPlugin()

        # Create context with required arguments
        context = AVCTContext(task_id="test_task", artifact_manager=mock_artifact_manager)

        # Run plugin
        await plugin.run(context)

        # Assert git diff is retrieved
        assert context["git_diff"] == "Mock git diff"
        mock_run.assert_called_once_with(
            ["git", "diff", "--staged"],
            capture_output=True,
            text=True
        )
