import pytest
from ..dependency_container import DependencyContainer
from ..artifact_manager import ArtifactManager
from ..openai_client import OpenAIClient
from ..step_registry import StepRegistry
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