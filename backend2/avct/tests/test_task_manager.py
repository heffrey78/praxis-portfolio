import pytest
import os
import json
from pathlib import Path
from ..task_manager import TaskManager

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