import pytest
from src.core.context import PipelineContext
from src.plugins.transform.commit_message_generation import CommitMessageGenerationPlugin
from unittest.mock import AsyncMock, MagicMock
from pathlib import Path

@pytest.mark.asyncio
async def test_commit_message_generation():
    # Create mock provider manager
    mock_provider = AsyncMock()
    mock_provider.chat.return_value = "Mock commit message"
    
    mock_provider_manager = AsyncMock()
    mock_provider_manager.get_chat_provider = lambda: mock_provider

    # Create plugin instance with mock provider manager
    plugin = CommitMessageGenerationPlugin(provider_manager=mock_provider_manager)

    # Create mock artifact manager with proper Path return values
    mock_artifact_manager = AsyncMock()
    mock_artifact_manager.save_artifact = AsyncMock()
    # Mock get_artifact_path to return a Path object, not a coroutine
    mock_artifact_manager.get_artifact_path = MagicMock(return_value=Path('/mock/path/to/artifact.json'))
    mock_artifact_manager.get_task_dir = MagicMock(return_value=Path('/mock/path'))
    
    # Create context with git_diff
    context = PipelineContext("test_task", mock_artifact_manager)
    context["git_diff"] = "Mock git diff"

    # Run plugin
    await plugin.run(context)

    # Assert commit message is generated
    assert context["commit_message"] == "Mock commit message"
    mock_provider.chat.assert_called_once_with([
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Generate a commit message for the following git diff:\nMock git diff"}
    ])
