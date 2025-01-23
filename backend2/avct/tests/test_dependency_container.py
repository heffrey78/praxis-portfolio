import pytest
from ..dependency_container import DependencyContainer
from ..artifact_manager import ArtifactManager
from ..openai_client import OpenAIClient
from ..step_registry import StepRegistry

def test_dependency_container_initialization():
    container = DependencyContainer()
    
    # Test default initialization
    assert isinstance(container.get_artifact_manager(), ArtifactManager)
    assert isinstance(container.get_openai_client(), OpenAIClient)
    assert isinstance(container.get_step_registry(), StepRegistry)

def test_dependency_container_with_config():
    config = {
        'artifacts_dir': '/custom/artifacts',
        'openai_api_key': 'test-key'
    }
    container = DependencyContainer(config)
    
    # Test custom configuration
    artifact_manager = container.get_artifact_manager()
    assert artifact_manager.base_dir == '/custom/artifacts'
    
    openai_client = container.get_openai_client()
    assert openai_client.api_key == 'test-key'

def test_dependency_container_instance_registration():
    container = DependencyContainer()
    
    # Create a test class and instance
    class TestService:
        def __init__(self, name: str):
            self.name = name
    
    test_instance = TestService("test")
    
    # Test registration and retrieval
    container.register_instance(TestService, test_instance)
    retrieved = container.get_instance(TestService)
    
    assert retrieved is test_instance
    assert retrieved.name == "test"
    
    # Test non-existent instance
    assert container.get_instance(str) is None 