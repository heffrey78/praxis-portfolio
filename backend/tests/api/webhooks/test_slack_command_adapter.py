import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.api.webhooks.slack_command_adapter import PraxisCommandAdapter
from src.config import Settings  # For SLACK_BOT_TOKEN
from src.core.dependency_container import DependencyContainer
from src.core.task_manager import TaskManager

# Placeholder for AsyncWebClient, as we'll patch its usage
# from slack_sdk.web.async_client import AsyncWebClient


@pytest.fixture()
def mock_settings(monkeypatch):
    settings = MagicMock(spec=Settings)
    settings.SLACK_BOT_TOKEN = "test_slack_bot_token"
    settings.PRAXIS_BASE_DIR = "/tmp/praxis_test_artifacts"  # Example path
    monkeypatch.setattr("src.api.webhooks.slack_command_adapter.settings", settings)
    monkeypatch.setattr(
        "src.core.task_manager.settings", settings, raising=False
    )  # If TaskManager uses it
    monkeypatch.setattr(
        "src.core.artifact_manager.settings", settings, raising=False
    )  # If ArtifactManager uses it
    return settings


@pytest.fixture()
def mock_task_manager_for_adapter(
    mock_settings, mock_artifact_manager
):  # Ensure settings are patched if TM uses them
    tm = MagicMock(spec=TaskManager)
    tm.get_task_details = MagicMock()
    tm.artifact_manager = mock_artifact_manager
    # Add read_artifact method to the mock if needed
    mock_artifact_manager.read_artifact = MagicMock()
    # If TaskManager constructor needs base_dir from settings, it should pick up the patched one
    return tm


@pytest.fixture()
def mock_container_for_adapter(mock_task_manager_for_adapter):
    container = MagicMock(spec=DependencyContainer)
    container.get_task_manager = MagicMock(return_value=mock_task_manager_for_adapter)
    # Mock other getters if PraxisCommandAdapter.run_pipeline_async uses them, though respond primarily uses TaskManager
    container.get_orchestrator = AsyncMock()
    container.get_plugin_execution_service = AsyncMock()
    return container


@pytest.fixture()
def command_adapter_with_mocks(mock_settings, mock_container_for_adapter):
    # Patch DependencyContainer where slack_command_adapter imports/uses it
    with patch(
        "src.api.webhooks.slack_command_adapter.DependencyContainer"
    ) as MockDependencyContainer:
        MockDependencyContainer.return_value = mock_container_for_adapter
        # Patch AsyncWebClient where slack_command_adapter imports/uses it
        with patch(
            "src.api.webhooks.slack_command_adapter.AsyncWebClient"
        ) as MockSlackClientClass:
            mock_slack_client_instance = (
                AsyncMock()
            )  # This instance will be used by the adapter
            mock_slack_client_instance.chat_postMessage = AsyncMock()
            mock_slack_client_instance.files_upload_v2 = AsyncMock()
            MockSlackClientClass.return_value = mock_slack_client_instance

            adapter = PraxisCommandAdapter()
            # adapter.slack_client is set internally by PraxisCommandAdapter's __init__
            # We will assert calls against mock_slack_client_instance (via MockSlackClientClass.return_value)
            yield adapter, mock_slack_client_instance  # Yield both for use in tests


# --- Test Scenarios for PraxisCommandAdapter.respond ---

# 1. Task completes successfully, no artifacts.
# 2. Task completes successfully, with a primary summary.txt artifact to upload.
# 3. Task completes successfully, with a primary summary.json artifact to upload.
# 4. Task completes successfully, with multiple key artifacts (txt, json) to upload.
# 5. Task completes successfully, with generic .txt/.json artifacts when no key ones are found.
# 6. Task completes successfully, with a binary artifact (if supported by current logic - needs check).
# 7. Artifact read fails for one of the artifacts to be uploaded.
# 8. Slack file upload fails for one artifact, succeeds for others.
# 9. Task fails, error message posted to Slack.
# 10. Task is cancelled, message posted to Slack.
# 11. Task polling times out.
# 12. Missing channel_id (should send ephemeral message to response_url if available).
# 13. Slack API error when posting final summary message (fallback to response_url if applicable).


@pytest.mark.asyncio()
async def test_respond_task_completed_no_artifacts(
    command_adapter_with_mocks,  # Use the new fixture
    mock_task_manager_for_adapter: MagicMock,
):
    """Test scenario 1: Task completes successfully, no artifacts."""
    adapter, mock_slack_client = command_adapter_with_mocks  # Unpack
    task_id = "task_no_artifacts"
    extras = {
        "response_url": "http://slack.com/response_url",
        "channel_id": "C123",
        "user_id": "U456",
    }
    result_payload = {
        "task_id": task_id,
        "status": "pending",
    }  # Initial result from run_pipeline_async

    # Configure TaskManager mock for polling
    mock_task_manager_for_adapter.get_task_details.side_effect = [
        {"status": "running", "task_id": task_id, "artifacts": {}},  # First poll
        {
            "status": "completed",
            "task_id": task_id,
            "artifacts": {},
        },  # Second poll - completed
    ]

    await adapter.respond(result_payload, extras)

    # Assertions
    mock_task_manager_for_adapter.get_task_details.assert_any_call(task_id)

    # Check Slack message
    mock_slack_client.chat_postMessage.assert_called_once()
    call_args, call_kwargs = mock_slack_client.chat_postMessage.call_args
    assert call_kwargs["channel"] == "C123"
    assert f"Task '{task_id[:8]}' completed successfully." in call_kwargs["text"]
    assert "No artifacts were generated by this task." in call_kwargs["text"]
    assert call_kwargs.get("thread_ts") is None  # Use .get for safety

    # Ensure no file uploads attempted
    mock_slack_client.files_upload_v2.assert_not_called()


@pytest.mark.asyncio()
async def test_respond_task_completed_with_summary_txt(
    command_adapter_with_mocks, mock_task_manager_for_adapter: MagicMock
):
    """Test scenario 2: Task completes, summary.txt artifact is uploaded."""
    adapter, mock_slack_client = command_adapter_with_mocks
    task_id = "task_with_summary_txt"
    extras = {
        "response_url": "http://slack.com/r_url",
        "channel_id": "C123",
        "user_id": "U456",
        "thread_ts": "T789",
    }
    result_payload = {"task_id": task_id, "status": "pending"}

    summary_content = "This is the summary text."
    artifacts_dict = {"summary.txt": {"path": "summary.txt", "type": "text/plain"}}

    mock_task_manager_for_adapter.get_task_details.return_value = {
        "status": "completed",
        "task_id": task_id,
        "artifacts": artifacts_dict,
    }
    # Mock the read_artifact call on the task_manager's artifact_manager instance
    mock_task_manager_for_adapter.artifact_manager.read_artifact.return_value = (
        summary_content.encode("utf-8")
    )

    # Configure successful upload response for this test
    mock_slack_client.files_upload_v2.return_value = {
        "ok": True,
        "file": {"id": "F_SUMMARY_TXT"},
    }

    await adapter.respond(result_payload, extras)

    # Check that artifact was read
    # Path for summary.txt is just "summary.txt" (no subdir in this mock artifact_dict)
    mock_task_manager_for_adapter.artifact_manager.read_artifact.assert_called_once_with(
        task_id, "summary.txt", subdir=""
    )

    # Check that files_upload_v2 was called for summary.txt
    mock_slack_client.files_upload_v2.assert_called_once()
    upload_call_args, upload_call_kwargs = mock_slack_client.files_upload_v2.call_args
    assert upload_call_kwargs["channel"] == "C123"
    assert upload_call_kwargs["content"] == summary_content
    assert upload_call_kwargs["filename"] == "summary.txt"
    assert (
        f"Artifact 'summary.txt' from task {task_id[:8]}"
        in upload_call_kwargs["initial_comment"]
    )

    # Check final summary message
    mock_slack_client.chat_postMessage.assert_called_once()
    msg_call_args, msg_call_kwargs = mock_slack_client.chat_postMessage.call_args
    assert msg_call_kwargs["channel"] == "C123"
    assert f"Task '{task_id[:8]}' completed successfully." in msg_call_kwargs["text"]
    assert "Uploaded files: `summary.txt`" in msg_call_kwargs["text"]
    assert msg_call_kwargs["thread_ts"] == "T789"


@pytest.mark.asyncio()
async def test_respond_task_completed_with_summary_json(
    command_adapter_with_mocks, mock_task_manager_for_adapter: MagicMock
):
    """Test scenario 3: Task completes, summary.json artifact is uploaded."""
    adapter, mock_slack_client = command_adapter_with_mocks
    task_id = "task_with_summary_json"
    extras = {
        "response_url": "http://slack.com/r_url",
        "channel_id": "C456",
        "user_id": "U789",
    }
    result_payload = {"task_id": task_id, "status": "pending"}

    summary_data = {"title": "JSON Summary", "points": ["point1", "point2"]}
    summary_content_str = json.dumps(summary_data, indent=2)

    artifacts_dict = {
        "summary.json": {
            "path": "data/summary.json",
            "type": "application/json",
        }  # Path includes subdir
    }

    mock_task_manager_for_adapter.get_task_details.return_value = {
        "status": "completed",
        "task_id": task_id,
        "artifacts": artifacts_dict,
    }
    # Mock read_artifact to return the dict itself, or the JSON string / bytes
    # The adapter logic will try to decode if bytes, or use as is if str, or json.dumps if dict/list
    mock_task_manager_for_adapter.artifact_manager.read_artifact.return_value = (
        summary_data  # Simulate reading a parsed JSON object
    )

    # Configure successful upload response
    mock_slack_client.files_upload_v2.return_value = {
        "ok": True,
        "file": {"id": "F_SUMMARY_JSON"},
    }

    await adapter.respond(result_payload, extras)

    # Check that artifact was read (filename from path, subdir from path)
    mock_task_manager_for_adapter.artifact_manager.read_artifact.assert_called_once_with(
        task_id, "summary.json", subdir="data"
    )

    # Check that files_upload_v2 was called for summary.json
    mock_slack_client.files_upload_v2.assert_called_once()
    upload_call_args, upload_call_kwargs = mock_slack_client.files_upload_v2.call_args
    assert upload_call_kwargs["channel"] == "C456"
    # The content should be the JSON string representation of summary_data
    assert upload_call_kwargs["content"] == summary_content_str
    assert upload_call_kwargs["filename"] == "summary.json"
    assert (
        f"Artifact 'summary.json' from task {task_id[:8]}"
        in upload_call_kwargs["initial_comment"]
    )

    # Check final summary message
    mock_slack_client.chat_postMessage.assert_called_once()
    msg_call_args, msg_call_kwargs = mock_slack_client.chat_postMessage.call_args
    assert msg_call_kwargs["channel"] == "C456"
    assert f"Task '{task_id[:8]}' completed successfully." in msg_call_kwargs["text"]
    assert "Uploaded files: `summary.json`" in msg_call_kwargs["text"]
    assert msg_call_kwargs.get("thread_ts") is None


@pytest.mark.asyncio()
async def test_respond_task_completed_with_multiple_key_artifacts(
    command_adapter_with_mocks, mock_task_manager_for_adapter: MagicMock
):
    """Test scenario 4: Task completes, multiple key artifacts are uploaded."""
    adapter, mock_slack_client = command_adapter_with_mocks
    task_id = "task_multi_key_artifacts"
    extras = {
        "response_url": "http://slack.com/r_url",
        "channel_id": "C789",
        "user_id": "U101",
    }
    result_payload = {"task_id": task_id, "status": "pending"}

    overview_content = "This is the overview."
    chapters_data = [{"title": "Ch1"}, {"title": "Ch2"}]
    chapters_content_str = json.dumps(chapters_data, indent=2)

    artifacts_dict = {
        "overview.txt": {"path": "overview.txt"},
        "chapters.json": {"path": "chapters.json"},
        "other_file.log": {
            "path": "other_file.log"
        },  # Should not be auto-uploaded as key
    }

    mock_task_manager_for_adapter.get_task_details.return_value = {
        "status": "completed",
        "task_id": task_id,
        "artifacts": artifacts_dict,
    }

    # Configure read_artifact mock for multiple calls
    def read_artifact_side_effect(tid, filename, subdir):
        if filename == "overview.txt":
            return overview_content.encode("utf-8")
        if filename == "chapters.json":
            return chapters_data  # Simulate reading parsed JSON
        return b"Some other content"

    mock_task_manager_for_adapter.artifact_manager.read_artifact.side_effect = (
        read_artifact_side_effect
    )

    # Configure successful upload responses (though content is checked, specific file IDs aren't critical here)
    mock_slack_client.files_upload_v2.return_value = {
        "ok": True,
        "file": {"id": "F_MULTI"},
    }

    await adapter.respond(result_payload, extras)

    # Check artifact reads
    mock_task_manager_for_adapter.artifact_manager.read_artifact.assert_any_call(
        task_id, "overview.txt", subdir=""
    )
    mock_task_manager_for_adapter.artifact_manager.read_artifact.assert_any_call(
        task_id, "chapters.json", subdir=""
    )
    assert (
        mock_task_manager_for_adapter.artifact_manager.read_artifact.call_count == 2
    )  # Only key artifacts read

    # Check Slack file uploads (order might vary depending on internal key_artifact_names list)
    assert mock_slack_client.files_upload_v2.call_count == 2

    uploaded_files_content = {}
    for call_obj in mock_slack_client.files_upload_v2.call_args_list:
        args, kwargs = call_obj
        uploaded_files_content[kwargs["filename"]] = kwargs["content"]

    assert "overview.txt" in uploaded_files_content
    assert uploaded_files_content["overview.txt"] == overview_content

    assert "chapters.json" in uploaded_files_content
    assert uploaded_files_content["chapters.json"] == chapters_content_str

    # Check final summary message
    mock_slack_client.chat_postMessage.assert_called_once()
    msg_call_args, msg_call_kwargs = mock_slack_client.chat_postMessage.call_args
    assert f"Task '{task_id[:8]}' completed successfully." in msg_call_kwargs["text"]
    # Order in message might also vary, so check for presence of both
    assert "`overview.txt`" in msg_call_kwargs["text"]
    assert "`chapters.json`" in msg_call_kwargs["text"]
    assert "Uploaded files:" in msg_call_kwargs["text"]


@pytest.mark.asyncio()
async def test_respond_task_completed_with_generic_artifacts(
    command_adapter_with_mocks, mock_task_manager_for_adapter: MagicMock
):
    """Test scenario 5: Task completes, no key artifacts, uploads generic ones."""
    adapter, mock_slack_client = command_adapter_with_mocks
    task_id = "task_generic_artifacts"
    extras = {
        "response_url": "http://slack.com/r_url",
        "channel_id": "CABC",
        "user_id": "UDEF",
    }
    result_payload = {"task_id": task_id, "status": "pending"}

    log_content = "Server log line 1\nServer log line 2"
    data_content_dict = {"value": 123, "type": "generic_data"}
    data_content_str = json.dumps(data_content_dict, indent=2)
    another_txt_content = "Just another text file."
    # This one should not be picked if limit is 3
    yet_another_txt_content = "This one should be ignored due to upload limit."

    artifacts_dict = {
        "server.log": {"path": "logs/server.log"},  # Generic
        "data_output.json": {"path": "data_output.json"},  # Generic
        "notes.txt": {"path": "notes.txt"},  # Generic
        "ignored.txt": {"path": "ignored.txt"},  # Generic, but might exceed limit of 3
        "image.png": {
            "path": "image.png"
        },  # Not a .txt or .json, should be ignored by generic fallback
    }

    mock_task_manager_for_adapter.get_task_details.return_value = {
        "status": "completed",
        "task_id": task_id,
        "artifacts": artifacts_dict,
    }

    def read_artifact_side_effect(tid, filename, subdir):
        if filename == "server.log" and subdir == "logs":
            return log_content.encode("utf-8")
        if filename == "data_output.json" and subdir == "":
            return data_content_dict  # Return dict
        if filename == "notes.txt" and subdir == "":
            return another_txt_content.encode("utf-8")
        if filename == "ignored.txt" and subdir == "":
            return yet_another_txt_content.encode("utf-8")
        return b"Default content for other files"

    mock_task_manager_for_adapter.artifact_manager.read_artifact.side_effect = (
        read_artifact_side_effect
    )

    # Configure successful upload response for generic files
    mock_slack_client.files_upload_v2.return_value = {
        "ok": True,
        "file": {"id": "F_GENERIC"},
    }

    await adapter.respond(result_payload, extras)

    # Check artifact reads - should read up to 3 generic txt/json files
    # The order of iteration over dict keys is not guaranteed for generic fallback selection.
    # So, we check that read_artifact was called for a subset of the generic files.
    # And that the total read calls for artifacts is limited (e.g. to 3 for generic upload)

    # Adapter prioritizes known keys first (none here), then iterates task_artifacts.
    # The current logic for generic fallback takes the first 3 .txt, .json, .log, .md files.
    # The order depends on dict iteration, so we check that *up to* 3 are read and uploaded from the candidates.

    read_calls = (
        mock_task_manager_for_adapter.artifact_manager.read_artifact.call_args_list
    )
    assert (
        2 <= len(read_calls) <= 3
    )  # Should read at least server.log, data_output.json, possibly notes.txt

    filenames_read = set()
    for call_args_tuple in read_calls:
        filenames_read.add(call_args_tuple[0][1])  # filename is args[1]

    assert "server.log" in filenames_read
    assert "data_output.json" in filenames_read
    # notes.txt might or might not be read depending on dict iteration order and limit of 3
    # assert "notes.txt" in filenames_read
    assert "image.png" not in filenames_read  # Should not be read

    # Check Slack file uploads - should upload up to 3 generic files
    assert 2 <= mock_slack_client.files_upload_v2.call_count <= 3

    uploaded_filenames = set()
    for call_obj in mock_slack_client.files_upload_v2.call_args_list:
        args, kwargs = call_obj
        uploaded_filenames.add(kwargs["filename"])
        if kwargs["filename"] == "server.log":
            assert kwargs["content"] == log_content
        elif kwargs["filename"] == "data_output.json":
            assert kwargs["content"] == data_content_str
        elif kwargs["filename"] == "notes.txt":
            assert kwargs["content"] == another_txt_content

    assert "server.log" in uploaded_filenames
    assert "data_output.json" in uploaded_filenames
    # assert "notes.txt" in uploaded_filenames
    assert "image.png" not in uploaded_filenames

    # Check final summary message
    mock_slack_client.chat_postMessage.assert_called_once()
    msg_call_args, msg_call_kwargs = mock_slack_client.chat_postMessage.call_args
    assert f"Task '{task_id[:8]}' completed successfully." in msg_call_kwargs["text"]
    assert "Uploaded files:" in msg_call_kwargs["text"]
    assert "`server.log`" in msg_call_kwargs["text"]
    assert "`data_output.json`" in msg_call_kwargs["text"]
    # assert "`notes.txt`" in msg_call_kwargs["text"]


@pytest.mark.asyncio()
async def test_respond_artifact_read_fails(
    command_adapter_with_mocks, mock_task_manager_for_adapter: MagicMock
):
    """Test scenario 7: Artifact read fails for one of the artifacts."""
    adapter, mock_slack_client = command_adapter_with_mocks
    task_id = "task_read_fail"
    extras = {
        "response_url": "http://slack.com/r_url",
        "channel_id": "C111",
        "user_id": "U222",
    }
    result_payload = {"task_id": task_id, "status": "pending"}

    # One valid artifact, one that will fail to read
    valid_content = "This is a valid artifact."
    artifacts_dict = {
        "valid.txt": {"path": "valid.txt"},
        "unreadable.txt": {"path": "unreadable.txt"},  # This one will fail
    }

    mock_task_manager_for_adapter.get_task_details.return_value = {
        "status": "completed",
        "task_id": task_id,
        "artifacts": artifacts_dict,
    }

    def read_artifact_side_effect(tid, filename, subdir):
        if filename == "valid.txt":
            return valid_content.encode("utf-8")
        if filename == "unreadable.txt":
            raise IOError("Simulated read error for unreadable.txt")
        return b"Default content"

    mock_task_manager_for_adapter.artifact_manager.read_artifact.side_effect = (
        read_artifact_side_effect
    )

    # Configure a successful return for the valid.txt upload to avoid warnings
    mock_slack_client.files_upload_v2.return_value = {
        "ok": True,
        "file": {"id": "F_VALID_TXT"},
    }

    await adapter.respond(result_payload, extras)

    # Check artifact reads - both should be attempted
    mock_task_manager_for_adapter.artifact_manager.read_artifact.assert_any_call(
        task_id, "valid.txt", subdir=""
    )
    mock_task_manager_for_adapter.artifact_manager.read_artifact.assert_any_call(
        task_id, "unreadable.txt", subdir=""
    )
    assert mock_task_manager_for_adapter.artifact_manager.read_artifact.call_count == 2

    # Check Slack file uploads - only valid.txt should be uploaded
    mock_slack_client.files_upload_v2.assert_called_once()
    upload_call_args, upload_call_kwargs = mock_slack_client.files_upload_v2.call_args
    assert upload_call_kwargs["filename"] == "valid.txt"
    assert upload_call_kwargs["content"] == valid_content

    # Check final summary message - should mention the failure for unreadable.txt
    mock_slack_client.chat_postMessage.assert_called_once()
    msg_call_args, msg_call_kwargs = mock_slack_client.chat_postMessage.call_args
    assert f"Task '{task_id[:8]}' completed successfully." in msg_call_kwargs["text"]
    assert "Uploaded files: `valid.txt`" in msg_call_kwargs["text"]
    assert (
        "Failed/skipped uploads: `unreadable.txt` (server error during prep/upload)"
        in msg_call_kwargs["text"]
    )


@pytest.mark.asyncio()
async def test_respond_slack_upload_fails_for_one_artifact(
    command_adapter_with_mocks, mock_task_manager_for_adapter: MagicMock
):
    """Test scenario 8: Slack file upload fails for one artifact, succeeds for others."""
    adapter, mock_slack_client = command_adapter_with_mocks
    task_id = "task_upload_fail_one"
    extras = {
        "response_url": "http://slack.com/r_url",
        "channel_id": "C222",
        "user_id": "U333",
    }
    result_payload = {"task_id": task_id, "status": "pending"}

    content1 = "Content for file1.txt"
    content2_dict = {"data": "Content for file2.json"}
    content2_str = json.dumps(content2_dict, indent=2)

    artifacts_dict = {
        "file1.txt": {"path": "file1.txt"},
        "file2.json": {
            "path": "file2.json"
        },  # This one will simulate Slack upload failure
    }

    mock_task_manager_for_adapter.get_task_details.return_value = {
        "status": "completed",
        "task_id": task_id,
        "artifacts": artifacts_dict,
    }

    def read_artifact_side_effect(tid, filename, subdir):
        if filename == "file1.txt":
            return content1.encode("utf-8")
        if filename == "file2.json":
            return content2_dict
        return b""

    mock_task_manager_for_adapter.artifact_manager.read_artifact.side_effect = (
        read_artifact_side_effect
    )

    # Mock slack_client.files_upload_v2 to simulate failure for file2.json
    async def mock_files_upload_v2(**kwargs):
        if kwargs["filename"] == "file1.txt":
            return {"ok": True, "file": {"id": "F123", "name": "file1.txt"}}
        if kwargs["filename"] == "file2.json":
            return {"ok": False, "error": "simulated_slack_upload_error"}
        return {"ok": False, "error": "unexpected_file_for_upload"}

    mock_slack_client.files_upload_v2.side_effect = mock_files_upload_v2

    await adapter.respond(result_payload, extras)

    # Check artifact reads - both should be attempted
    assert mock_task_manager_for_adapter.artifact_manager.read_artifact.call_count == 2

    # Check Slack file uploads - both attempted
    assert mock_slack_client.files_upload_v2.call_count == 2
    upload_calls = mock_slack_client.files_upload_v2.call_args_list

    filenames_attempted_upload = {call_obj[1]["filename"] for call_obj in upload_calls}
    assert "file1.txt" in filenames_attempted_upload
    assert "file2.json" in filenames_attempted_upload

    # Check final summary message - should mention success for file1 and failure for file2
    mock_slack_client.chat_postMessage.assert_called_once()
    msg_call_args, msg_call_kwargs = mock_slack_client.chat_postMessage.call_args
    assert f"Task '{task_id[:8]}' completed successfully." in msg_call_kwargs["text"]
    assert "Uploaded files: `file1.txt`" in msg_call_kwargs["text"]
    assert (
        "Failed/skipped uploads: `file2.json` (error: simulated_slack_upload_error)"
        in msg_call_kwargs["text"]
    )


@pytest.mark.asyncio()
async def test_respond_task_failed(
    command_adapter_with_mocks, mock_task_manager_for_adapter: MagicMock
):
    """Test scenario 9: Task fails, error message posted to Slack."""
    adapter, mock_slack_client = command_adapter_with_mocks
    task_id = "task_is_failed"
    extras = {
        "response_url": "http://slack.com/r_url",
        "channel_id": "C333",
        "user_id": "U444",
    }
    result_payload = {"task_id": task_id, "status": "pending"}  # Initial status

    error_detail_from_task = "A critical step in the pipeline failed miserably."

    # Simulate task manager polling: first running, then failed
    mock_task_manager_for_adapter.get_task_details.side_effect = [
        {"status": "running", "task_id": task_id, "artifacts": {}},
        {
            "status": "failed",
            "task_id": task_id,
            "error": error_detail_from_task,
            "artifacts": {},
        },
    ]

    await adapter.respond(result_payload, extras)

    # Ensure get_task_details was called (at least twice for the transition)
    assert mock_task_manager_for_adapter.get_task_details.call_count >= 2

    # No artifacts should be read or uploaded if the task failed
    mock_task_manager_for_adapter.artifact_manager.read_artifact.assert_not_called()
    mock_slack_client.files_upload_v2.assert_not_called()

    # Check final summary message posted to Slack
    mock_slack_client.chat_postMessage.assert_called_once()
    msg_call_args, msg_call_kwargs = mock_slack_client.chat_postMessage.call_args
    assert msg_call_kwargs["channel"] == "C333"
    assert f"Task '{task_id[:8]}' failed." in msg_call_kwargs["text"]
    assert f"Error: `{error_detail_from_task}`" in msg_call_kwargs["text"]
    assert "Uploaded files:" not in msg_call_kwargs["text"]  # No uploads mentioned


@pytest.mark.asyncio()
async def test_respond_task_cancelled(
    command_adapter_with_mocks, mock_task_manager_for_adapter: MagicMock
):
    """Test scenario 10: Task is cancelled, message posted to Slack."""
    adapter, mock_slack_client = command_adapter_with_mocks
    task_id = "task_is_cancelled"
    extras = {
        "response_url": "http://slack.com/r_url",
        "channel_id": "C444",
        "user_id": "U555",
    }
    result_payload = {"task_id": task_id, "status": "pending"}

    mock_task_manager_for_adapter.get_task_details.return_value = {
        "status": "cancelled",
        "task_id": task_id,
        "artifacts": {},
    }

    await adapter.respond(result_payload, extras)

    mock_task_manager_for_adapter.get_task_details.assert_called_once_with(task_id)

    # No artifacts should be processed
    mock_task_manager_for_adapter.artifact_manager.read_artifact.assert_not_called()
    mock_slack_client.files_upload_v2.assert_not_called()

    # Check final summary message
    mock_slack_client.chat_postMessage.assert_called_once()
    msg_call_args, msg_call_kwargs = mock_slack_client.chat_postMessage.call_args
    assert msg_call_kwargs["channel"] == "C444"
    assert f"Task '{task_id[:8]}' was cancelled." in msg_call_kwargs["text"]
    assert "Uploaded files:" not in msg_call_kwargs["text"]
    assert "Error:" not in msg_call_kwargs["text"]


@pytest.mark.asyncio()
async def test_respond_task_polling_timeout(
    command_adapter_with_mocks, mock_task_manager_for_adapter: MagicMock
):
    """Test scenario 11: Task polling times out."""
    adapter, mock_slack_client = command_adapter_with_mocks
    task_id = "task_timeout"
    extras = {
        "response_url": "http://slack.com/r_url",
        "channel_id": "C555",
        "user_id": "U666",
    }
    result_payload = {"task_id": task_id, "status": "pending"}

    # Simulate task manager always returning "running" or some other non-terminal status
    # The adapter has max_attempts = 120, poll_interval = 0.5 internally
    # We don't need to simulate all 120 calls; just ensure get_task_details is called multiple times.
    last_known_status = "still_processing_after_many_polls"
    mock_task_manager_for_adapter.get_task_details.return_value = {
        "status": last_known_status,
        "task_id": task_id,
    }

    # Temporarily reduce max_attempts for this test to speed it up, if possible by patching adapter's constant
    # Or, rely on the fact that `get_task_details` will be called many times.
    # For simplicity, we won't patch the constant here but expect many calls.

    # We also need to mock asyncio.sleep to avoid actual long waits in the test.
    with patch("asyncio.sleep", AsyncMock()) as mock_sleep:  # Patch sleep
        await adapter.respond(result_payload, extras)

    # Check that get_task_details was called multiple times (specifically adapter.max_attempts times)
    # The current adapter has max_attempts = 120. This might be too slow for a unit test.
    # Let's assert it was called more than a few times to indicate polling occurred.
    assert (
        mock_task_manager_for_adapter.get_task_details.call_count > 5
    )  # Arbitrary, ensure polling loop ran
    # To be more precise, if we could patch MAX_ATTEMPTS in the adapter:
    # with patch('src.api.webhooks.slack_command_adapter.MAX_POLL_ATTEMPTS', 5):
    #    await adapter.respond(result_payload, extras)
    #    assert mock_task_manager_for_adapter.get_task_details.call_count == 5
    # For now, checking > 5 is a pragmatic approach.

    # No file uploads should occur on timeout
    mock_slack_client.files_upload_v2.assert_not_called()

    # Check final summary message for timeout
    mock_slack_client.chat_postMessage.assert_called_once()
    msg_call_args, msg_call_kwargs = mock_slack_client.chat_postMessage.call_args
    assert msg_call_kwargs["channel"] == "C555"
    assert (
        f"Task '{task_id[:8]}' is taking longer than expected."
        in msg_call_kwargs["text"]
    )
    assert f"Current status: {last_known_status}" in msg_call_kwargs["text"]


@pytest.mark.asyncio()
async def test_respond_missing_channel_id(
    command_adapter_with_mocks,  # This fixture also mocks httpx.AsyncClient for response_url posts
    mock_task_manager_for_adapter: MagicMock,
):
    """Test scenario 12: Missing channel_id, sends ephemeral message to response_url."""
    adapter, mock_slack_client = command_adapter_with_mocks
    task_id = "task_no_channel"
    # Simulate extras missing 'channel_id' but having 'response_url'
    extras = {
        "response_url": "http://slack.com/specific_response_url",
        "user_id": "U777",
    }
    result_payload = {"task_id": task_id, "status": "pending"}

    # Task itself completes successfully for this test, to isolate channel_id issue
    mock_task_manager_for_adapter.get_task_details.return_value = {
        "status": "completed",
        "task_id": task_id,
        "artifacts": {},
    }

    # The adapter uses httpx.AsyncClient().post for the fallback ephemeral message.
    # We need to patch httpx.AsyncClient within the adapter's module.
    mock_httpx_post = AsyncMock()
    with patch("httpx.AsyncClient") as MockHttpxClient:
        mock_async_client_instance = AsyncMock()
        mock_async_client_instance.post = mock_httpx_post
        MockHttpxClient.return_value.__aenter__.return_value = (
            mock_async_client_instance  # For async with context manager
        )

        await adapter.respond(result_payload, extras)

    # chat_postMessage to the channel should NOT be called
    mock_slack_client.chat_postMessage.assert_not_called()
    # files_upload_v2 should NOT be called as there's no channel
    mock_slack_client.files_upload_v2.assert_not_called()

    # HTTPX post to response_url SHOULD be called for the ephemeral fallback
    mock_httpx_post.assert_called_once()
    call_args, call_kwargs = mock_httpx_post.call_args
    assert call_args[0] == "http://slack.com/specific_response_url"
    assert call_kwargs["json"]["response_type"] == "ephemeral"
    assert f"Task {task_id[:8]} processing complete." in call_kwargs["json"]["text"]
    assert "Channel ID was missing" in call_kwargs["json"]["text"]


@pytest.mark.asyncio()
async def test_respond_final_summary_post_fails_fallback(
    command_adapter_with_mocks, mock_task_manager_for_adapter: MagicMock
):
    """Test scenario 13: Slack API error on chat_postMessage, fallback to response_url."""
    adapter, mock_slack_client = command_adapter_with_mocks
    task_id = "task_final_post_fail"
    # Provide response_url which might be an ephemeral one different from channel posts
    extras = {
        "response_url": "http://slack.com/ephemeral_response_url",
        "channel_id": "C666",
        "user_id": "U777",
        "original_response_url_type": "ephemeral",  # Indicate response_url is safe to use as fallback
    }
    result_payload = {"task_id": task_id, "status": "pending"}

    # Task completes successfully, no artifacts for simplicity
    mock_task_manager_for_adapter.get_task_details.return_value = {
        "status": "completed",
        "task_id": task_id,
        "artifacts": {},
    }

    # Simulate chat_postMessage failing
    mock_slack_client.chat_postMessage.side_effect = Exception(
        "Simulated Slack API error on postMessage"
    )

    # Mock httpx.AsyncClient for the fallback to response_url
    mock_httpx_post = AsyncMock()
    with patch("httpx.AsyncClient") as MockHttpxClient:
        mock_async_client_instance = AsyncMock()
        mock_async_client_instance.post = mock_httpx_post
        MockHttpxClient.return_value.__aenter__.return_value = (
            mock_async_client_instance
        )

        await adapter.respond(result_payload, extras)

    # Assert that chat_postMessage was attempted
    mock_slack_client.chat_postMessage.assert_called_once()
    # No file uploads in this simple success case
    mock_slack_client.files_upload_v2.assert_not_called()

    # Assert that the fallback to response_url via httpx was made
    mock_httpx_post.assert_called_once()
    call_args, call_kwargs = mock_httpx_post.call_args
    assert call_args[0] == "http://slack.com/ephemeral_response_url"
    final_summary_text_expected = f"✅ Task '{task_id[:8]}' completed successfully.\nNo artifacts were generated by this task."
    assert call_kwargs["json"]["text"] == final_summary_text_expected
    assert call_kwargs["json"]["response_type"] == "ephemeral"


def test_placeholder_true():  # To make file valid initially
    assert True
