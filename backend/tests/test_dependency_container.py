import pytest
from src.core.dependency_container import DependencyContainer
from src.core.artifact_manager import ArtifactManager
from src.core.step_registry import StepRegistry
import os
from pathlib import Path

def test_dependency_container_initialization():
    container = DependencyContainer()
    
    # Test default initialization
    assert isinstance(container.get_artifact_manager(), ArtifactManager)
    assert isinstance(container.get_step_registry(), StepRegistry)


def test_dependency_container_instance_registration():
    container = DependencyContainer()
    
    # Create a test class and instance
    class CustomService:
        pass
    
    instance = CustomService()
    
    # Test registration and retrieval
    container.register_instance(CustomService, instance)
    retrieved = container.get_instance(CustomService)
    
    assert retrieved is instance
    
    # Test non-existent instance
    assert container.get_instance(str) is None

def test_dependency_container_task_manager(tmp_path: Path):
    """Test that the task manager is properly initialized and accessible."""
    
    # Configure DependencyContainer to use the temporary path for artifacts
    # This ensures that TaskManager also uses this temporary path.
    container = DependencyContainer(config={"artifacts_dir": str(tmp_path)})
    task_manager = container.get_task_manager()
    
    # Ensure the history file is also within tmp_path for isolation
    # The TaskManager should ideally pick this up from its base_dir
    assert task_manager.history_file.parent == tmp_path

    # Create a test task
    pipeline_id_to_test = "test_pipeline_for_task_manager"
    params_to_test = {"param_tm": "value_tm"}
    task_id = task_manager.create_task(pipeline_id_to_test, params_to_test)
    
    # Verify task directory was created
    task_dir = task_manager.get_task_dir(task_id)
    assert task_dir.exists()
    assert task_dir.is_dir()
    assert task_dir.parent == tmp_path
    
    # Verify we can find a task by its parameters
    # This should now reliably find the task created in this test run
    # because task_history.json is also in tmp_path.
    found_id = task_manager.find_task_by_params(pipeline_id_to_test, "param_tm", "value_tm")
    assert found_id is not None
    assert found_id == task_id

    # Verify the directory for the found task exists
    found_task_dir = task_manager.get_task_dir(found_id)
    assert found_task_dir.exists()
    assert found_task_dir == task_dir 