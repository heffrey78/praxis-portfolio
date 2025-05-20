import pytest
import json
import shutil
from src.core.task_manager import TaskManager
from datetime import datetime, timedelta, UTC
from pathlib import Path

def test_task_creation(temp_artifacts_dir):
    """Test that tasks are created with unique IDs and proper directories."""
    manager = TaskManager(str(temp_artifacts_dir))
    
    # Create a task
    task_id = manager.create_task("test_pipeline", {"param1": "value1"})
    
    # Check that the task directory was created
    task_dir = temp_artifacts_dir / task_id
    assert task_dir.exists()
    assert task_dir.is_dir()
    
    # Check that the history file was created
    history_file = temp_artifacts_dir / "task_history.json"
    assert history_file.exists()
    
    # Check the history file contents
    with open(history_file, "r") as f:
        history = json.load(f)
        assert "tasks" in history
        assert task_id in history["tasks"]
        task = history["tasks"][task_id]
        assert task["pipeline_id"] == "test_pipeline"
        assert task["params"] == {"param1": "value1"}
        assert task["status"] == "created"

def test_unique_task_ids(temp_artifacts_dir):
    """Test that each task gets a unique ID."""
    manager = TaskManager(str(temp_artifacts_dir))
    
    # Create multiple tasks
    task_ids = set()
    for i in range(5):
        task_id = manager.create_task("test_pipeline", {"index": i})
        task_ids.add(task_id)
    
    # Check that all IDs are unique
    assert len(task_ids) == 5

def test_find_task_by_params(temp_artifacts_dir):
    """Test finding a task by its parameters."""
    manager = TaskManager(str(temp_artifacts_dir))
    
    # Create a task
    task_id = manager.create_task("test_pipeline", {"url": "https://example.com"})
    
    # Find the task by parameter
    found_id = manager.find_task_by_params("test_pipeline", "url", "https://example.com")
    assert found_id == task_id
    
    # Try to find a non-existent task
    not_found = manager.find_task_by_params("test_pipeline", "url", "invalid")
    assert not_found is None

def test_get_task_dir(temp_artifacts_dir):
    """Test getting the directory for a task."""
    manager = TaskManager(str(temp_artifacts_dir))
    
    # Create a task
    task_id = manager.create_task("test_pipeline", {})
    
    # Get the task directory
    task_dir = manager.get_task_dir(task_id)
    assert task_dir == temp_artifacts_dir / task_id
    assert task_dir.exists()
    assert task_dir.is_dir()

def test_get_task_history_empty(temp_artifacts_dir):
    """Test getting task history when no tasks exist."""
    manager = TaskManager(str(temp_artifacts_dir))
    tasks = manager.get_task_history()
    assert tasks == []

def test_get_task_history_sorting(temp_artifacts_dir):
    """Test that tasks are returned sorted by creation date."""
    manager = TaskManager(str(temp_artifacts_dir))
    
    # Create tasks with different dates
    base_time = datetime.now(UTC)
    tasks_data = {
        "task1": {
            "task_id": "task1",
            "pipeline_id": "pipeline1",
            "params": {"param1": "value1"},
            "created_at": (base_time - timedelta(hours=2)).isoformat(),
            "status": "created"
        },
        "task2": {
            "task_id": "task2",
            "pipeline_id": "pipeline2",
            "params": {"param2": "value2"},
            "created_at": base_time.isoformat(),
            "status": "created"
        },
        "task3": {
            "task_id": "task3",
            "pipeline_id": "pipeline3",
            "params": {},
            "created_at": (base_time - timedelta(hours=1)).isoformat(),
            "status": "created"
        }
    }
    
    # Write tasks directly to history file
    history_data = {"tasks": tasks_data}
    with open(manager.history_file, "w") as f:
        json.dump(history_data, f)
    
    # Get task history
    tasks = manager.get_task_history()
    
    # Verify sorting and formatting
    assert len(tasks) == 3
    assert tasks[0]["id"] == "task2"[:8]  # Most recent first
    assert tasks[1]["id"] == "task3"[:8]
    assert tasks[2]["id"] == "task1"[:8]

def test_get_task_history_formatting(temp_artifacts_dir):
    """Test that task records are properly formatted."""
    manager = TaskManager(str(temp_artifacts_dir))
    
    # Create a task with known data
    test_time = datetime(2024, 1, 15, 14, 30, tzinfo=UTC)
    task_data = {
        "test_task": {
            "task_id": "test_task",
            "pipeline_id": "test_pipeline",
            "params": {"url": "https://example.com"},
            "created_at": test_time.isoformat(),
            "status": "completed"
        }
    }
    
    # Write task to history file
    history_data = {"tasks": task_data}
    with open(manager.history_file, "w") as f:
        json.dump(history_data, f)
    
    # Get task history
    tasks = manager.get_task_history()
    
    # Verify formatting
    assert len(tasks) == 1
    task = tasks[0]
    assert task["id"] == "test_tas"  # First 8 chars
    assert task["pipeline_id"] == "test_pipeline"
    assert task["created_at"] == "Jan 15, 2024 14:30"
    assert task["params"] == {"url": "https://example.com"}
    assert task["status"] == "completed"

def test_get_task_history_corrupted_file(temp_artifacts_dir):
    """Test handling of corrupted history file."""
    manager = TaskManager(str(temp_artifacts_dir))
    
    # Write invalid JSON to history file
    with open(manager.history_file, "w") as f:
        f.write("invalid json content")
    
    # Verify error handling - should log an error and return empty list
    history = manager.get_task_history()
    assert history == []

def test_export_task_directory(temp_artifacts_dir, tmp_path):
    """Test exporting a task directory without compression."""
    manager = TaskManager(str(temp_artifacts_dir))
    
    # Create a task with a test file
    task_id = manager.create_task("test_pipeline", {"param1": "value1"})
    task_dir = manager.get_task_dir(task_id)
    test_file = task_dir / "test.txt"
    test_file.write_text("test content")
    
    # Export the task
    export_path = tmp_path / "exported_task"
    result = manager.export_task(task_id, export_path, compress=False)
    
    # Verify export - should be in a subdirectory with task_id
    expected_path = export_path / task_id
    assert result == expected_path
    assert result.exists()
    assert result.is_dir()
    assert (result / "test.txt").exists()
    assert (result / "test.txt").read_text() == "test content"

def test_export_task_zip(temp_artifacts_dir, tmp_path):
    """Test exporting a task as a zip archive."""
    manager = TaskManager(str(temp_artifacts_dir))
    
    # Create a task with a test file
    task_id = manager.create_task("test_pipeline", {"param1": "value1"})
    task_dir = manager.get_task_dir(task_id)
    test_file = task_dir / "test.txt"
    test_file.write_text("test content")
    
    # Export the task
    export_path = tmp_path / "exported_task"
    result = manager.export_task(task_id, export_path, compress=True)
    
    # Verify export - should be in a subdirectory with task_id
    expected_path = export_path / f"{task_id}.zip"
    assert result == expected_path
    assert result.exists()
    assert result.is_file()
    
    # Extract and verify contents
    extract_dir = tmp_path / "extracted"
    shutil.unpack_archive(str(result), str(extract_dir), 'zip')
    assert (extract_dir / "test.txt").exists()
    assert (extract_dir / "test.txt").read_text() == "test content"

def test_export_task_nonexistent(temp_artifacts_dir, tmp_path):
    """Test exporting a nonexistent task."""
    manager = TaskManager(str(temp_artifacts_dir))
    
    with pytest.raises(ValueError, match="Task directory not found"):
        manager.export_task("nonexistent", tmp_path / "export", False)

def test_export_task_existing_destination(temp_artifacts_dir, tmp_path):
    """Test exporting to an existing destination without compression."""
    manager = TaskManager(str(temp_artifacts_dir))
    
    # Create a task
    task_id = manager.create_task("test_pipeline", {})
    
    # Create destination directory that would conflict with task export
    export_path = tmp_path / "export"
    target_dir = export_path / task_id
    target_dir.mkdir(parents=True)
    
    # Attempt export
    with pytest.raises(ValueError, match="Destination already exists"):
        manager.export_task(task_id, export_path, False)

def test_get_task_details(temp_artifacts_dir):
    """Test getting formatted task details."""
    manager = TaskManager(str(temp_artifacts_dir))
    
    # Create a task
    params = {"url": "https://example.com"}
    task_id = manager.create_task("test_pipeline", params)
    
    # Get task details
    details = manager.get_task_details(task_id)
    
    # Verify details
    assert details is not None
    assert details["id"] == task_id[:8]
    assert details["task_id"] == task_id
    assert details["pipeline_id"] == "test_pipeline"
    assert details["params"] == params
    assert details["status"] == "created"
    # Verify date format
    datetime.strptime(details["created_at"], "%b %d, %Y %H:%M")

def test_get_task_details_nonexistent(temp_artifacts_dir):
    """Test getting details for a nonexistent task."""
    manager = TaskManager(str(temp_artifacts_dir))
    
    details = manager.get_task_details("nonexistent")
    assert details is None

def test_get_task_details_corrupted_file(temp_artifacts_dir):
    """Test getting details with corrupted history file."""
    manager = TaskManager(str(temp_artifacts_dir))
    
    # Create corrupted history file
    with open(manager.history_file, "w") as f:
        f.write("invalid json")
    
    # Should log an error and return None for corrupted file
    details = manager.get_task_details("any-id")
    assert details is None

def test_get_task_history_includes_task_id(temp_artifacts_dir):
    """Test that task history includes both short and full IDs."""
    manager = TaskManager(str(temp_artifacts_dir))
    
    # Create a task
    task_id = manager.create_task("test_pipeline", {"param1": "value1"})
    
    # Get task history
    tasks = manager.get_task_history()
    
    # Verify both IDs are present
    assert len(tasks) == 1
    task = tasks[0]
    assert task["id"] == task_id[:8]  # Short ID
    assert task["task_id"] == task_id  # Full ID
    assert len(task["task_id"]) > len(task["id"])  # Full ID should be longer than short ID 

def test_update_task_status(temp_artifacts_dir):
    """Test updating task status."""
    manager = TaskManager(str(temp_artifacts_dir))
    
    # Create a task
    task_id = manager.create_task("test_pipeline", {})
    
    # Update status
    manager.update_task_status(task_id, "running")
    
    # Verify status was updated
    details = manager.get_task_details(task_id)
    assert details is not None
    assert details["status"] == "running"
    
    # Update status again
    manager.update_task_status(task_id, "completed")
    details = manager.get_task_details(task_id)
    assert details is not None
    assert details["status"] == "completed"
    
    # Test updating nonexistent task - should log a warning and not raise
    manager.update_task_status("nonexistent", "running")
    # Ensure no error was raised and a warning was logged (manual check or advanced logging capture)

def test_set_task_error(temp_artifacts_dir):
    """Test setting task error."""
    manager = TaskManager(str(temp_artifacts_dir))
    
    # Create a task
    task_id = manager.create_task("test_pipeline", {})
    
    # Set error
    error_msg = "Pipeline execution failed"
    manager.set_task_error(task_id, error_msg)
    
    # Verify error was set and status updated
    tasks = manager._read_task_history()
    assert tasks is not None
    task = tasks[task_id]
    assert task["error"] == error_msg
    assert task["status"] == "failed"
    
    # Test setting error for nonexistent task - should log a warning and not raise
    manager.set_task_error("nonexistent", "error")
    # Ensure no error was raised and a warning was logged (manual check or advanced logging capture) 