import pytest
from avct.core.dependency_container import DependencyContainer
from avct.core.artifact_manager import ArtifactManager
from avct.core.openai_client import OpenAIClient
from avct.core.step_registry import StepRegistry
import os

def test_dependency_container_initialization():
    container = DependencyContainer()
    
    # Test default initialization
    assert isinstance(container.get_artifact_manager(), ArtifactManager)
    assert isinstance(container.get_openai_client(), OpenAIClient)
    assert isinstance(container.get_step_registry(), StepRegistry)

def test_dependency_container_with_config():
    config = {
        'artifacts_dir': os.path.join(os.getcwd(), 'custom_artifacts'),
        'openai_api_key': 'test-key'
    }
    container = DependencyContainer(config)
    
    # Test custom configuration
    artifact_manager = container.get_artifact_manager()
    assert str(artifact_manager.base_dir).endswith('custom_artifacts')
    
    openai_client = container.get_openai_client()
    assert openai_client.api_key == 'test-key'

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

def test_dependency_container_task_manager():
    """Test that the task manager is properly initialized and accessible."""
    container = DependencyContainer()
    task_manager = container.get_task_manager()
    
    # Create a test task
    task_id = task_manager.create_task("test_pipeline", {"param": "value"})
    
    # Verify task directory was created
    task_dir = task_manager.get_task_dir(task_id)
    assert task_dir.exists()
    assert task_dir.is_dir()
    
    # Verify we can find a task by its parameters
    found_id = task_manager.find_task_by_params("test_pipeline", "param", "value")
    assert found_id is not None
    assert task_manager.get_task_dir(found_id).exists() 