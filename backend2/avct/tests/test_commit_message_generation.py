import pytest
from avct.core.context import AVCTContext
from avct.plugins.transform.commit_message_generation import CommitMessageGenerationPlugin
from unittest.mock import AsyncMock

@pytest.mark.asyncio
async def test_commit_message_generation():
    # Mock OpenAIClient
    mock_openai_client = AsyncMock()
    mock_openai_client.chat.return_value = "Mock commit message"

    # Create plugin instance with mock client
    plugin = CommitMessageGenerationPlugin(openai_client=mock_openai_client)

    # Create context with git_diff
    context = AVCTContext()
    context["git_diff"] = "Mock git diff"

    # Run plugin
    await plugin.run(context)

    # Assert commit message is generated
    assert context["commit_message"] == "Mock commit message"
    mock_openai_client.chat.assert_called_once_with(
        "Generate a commit message for the following git diff:\nMock git diff"
    )
