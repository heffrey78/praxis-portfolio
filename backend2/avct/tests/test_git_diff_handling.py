import pytest
from avct.core.context import AVCTContext
from avct.plugins.git_diff_handling import GitDiffHandlingPlugin
from unittest.mock import patch

@pytest.mark.asyncio
async def test_git_diff_handling():
    # Mock subprocess.run to return a mock git diff
    with patch("subprocess.run") as mock_run:
        mock_run.return_value.returncode = 0
        mock_run.return_value.stdout = "Mock git diff"

        # Create plugin instance
        plugin = GitDiffHandlingPlugin()

        # Create context
        context = AVCTContext()

        # Run plugin
        await plugin.run(context)

        # Assert git diff is retrieved
        assert context["git_diff"] == "Mock git diff"
        mock_run.assert_called_once_with(
            ["git", "diff", "--cached"],
            capture_output=True,
            text=True
        )
