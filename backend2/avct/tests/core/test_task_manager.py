"""Tests for TaskManager functionality."""
import pytest
from pathlib import Path
from avct.core.task_manager import TaskManager

@pytest.fixture
def temp_task_dir(tmp_path):
    """Create a temporary directory for tasks."""
    task_dir = tmp_path / "tasks"
    task_dir.mkdir()
    return task_dir

def test_task_creation(temp_task_dir):
    """Test basic task creation."""
    manager = TaskManager(str(temp_task_dir))
    task_id = manager.create_task("test_pipeline", {"param": "value"})
    
    # Verify task directory was created
    task_dir = temp_task_dir / task_id
    assert task_dir.exists()
    assert task_dir.is_dir()
    
    # Verify task history was recorded
    history_file = temp_task_dir / "task_history.json"
    assert history_file.exists()

def test_get_task_dir(temp_task_dir):
    """Test getting task directory."""
    manager = TaskManager(str(temp_task_dir))
    task_id = manager.create_task("test_pipeline", {"param": "value"})
    
    task_dir = manager.get_task_dir(task_id)
    assert task_dir == temp_task_dir / task_id
    assert task_dir.exists()
    assert task_dir.is_dir()

def test_task_directory_structure(temp_task_dir):
    """Test that task directories are created with correct structure."""
    manager = TaskManager(str(temp_task_dir))
    task_id = manager.create_task("test_pipeline", {"param": "value"})
    
    # Get task directory
    task_dir = temp_task_dir / task_id
    
    # Verify directory exists and is writable
    assert task_dir.exists()
    assert task_dir.is_dir()
    
    # Test we can write to the directory
    test_file = task_dir / "test.txt"
    test_file.write_text("test")
    assert test_file.exists()
    assert test_file.read_text() == "test" 