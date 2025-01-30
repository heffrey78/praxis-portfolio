import pytest
from unittest.mock import AsyncMock, MagicMock
from avct.core.context import AVCTContext
from avct.plugins.transform.commit_message_generation import CommitMessageGenerationPlugin

@pytest.mark.asyncio
async def test_commit_message_generation():
    # Mock OpenAIClient
    mock_openai_client = AsyncMock()
    mock_openai_client.chat.return_value = "Mock commit message"
    
    # Create plugin instance with mock client
    plugin = CommitMessageGenerationPlugin(openai_client=mock_openai_client)
    
    # Create mock artifact manager
    mock_artifact_manager = AsyncMock()
    mock_artifact_manager.get_task_dir.return_value = "/mock/task/dir"
    mock_artifact_manager.save_artifact.return_value = "/mock/task/dir/commit_message.json"
    
    # Create context with git_diff
    context = AVCTContext(task_id="test_task", artifact_manager=mock_artifact_manager)
    context["git_diff"] = "test diff content"  # Small diff that won't be chunked
    
    # Run plugin
    await plugin.run(context)
    
    # For a small diff, we expect only one call to OpenAI
    assert mock_openai_client.chat.call_count == 1
    assert "test diff content" in mock_openai_client.chat.call_args[0][0][1]["content"]
    
    # Verify commit message was saved
    assert context["commit_message"] == "Mock commit message"

@pytest.mark.asyncio
async def test_commit_message_generation_with_large_diff():
    # Mock OpenAIClient
    mock_openai_client = AsyncMock()
    mock_openai_client.chat.return_value = "Mock commit message"
    
    # Create plugin instance with mock client
    plugin = CommitMessageGenerationPlugin(openai_client=mock_openai_client)
    
    # Create mock artifact manager
    mock_artifact_manager = AsyncMock()
    mock_artifact_manager.get_task_dir.return_value = "/mock/task/dir"
    mock_artifact_manager.save_artifact.return_value = "/mock/task/dir/commit_message.json"
    
    # Create context with large git_diff that will be chunked
    context = AVCTContext(task_id="test_task", artifact_manager=mock_artifact_manager)
    context["git_diff"] = "test diff content\n" * 1000  # Large diff that will be chunked
    
    # Run plugin
    await plugin.run(context)
    
    # For a large diff, we expect multiple calls to OpenAI (at least 2)
    assert mock_openai_client.chat.call_count > 1
    
    # Verify commit message was saved
    assert context["commit_message"] == "Mock commit message"
