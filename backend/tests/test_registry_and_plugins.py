import pytest
from pydantic import BaseModel
from src.core.step_registry import StepRegistry
from src.plugins.plugin_base import PluginBase
from src.core.dependency_container import DependencyContainer

def test_registry_registration():
    container = DependencyContainer()
    registry = StepRegistry(container)
    
    class TestOutputModel(BaseModel):
        result: str
    
    class TestPlugin(PluginBase):
        OutputModel = TestOutputModel
        
        async def run(self, context):
            pass
            
    registry.register_plugin("test", TestPlugin)
    assert registry.hasPlugin("test")
    
def test_registry_invalid_plugin():
    container = DependencyContainer()
    registry = StepRegistry(container)
    
    class InvalidPlugin:
        pass
        
    with pytest.raises(TypeError):
        registry.register_plugin("invalid", InvalidPlugin)
        
def test_registry_duplicate_registration():
    container = DependencyContainer()
    registry = StepRegistry(container)
    
    class TestOutputModel(BaseModel):
        result: str
    
    class TestPlugin(PluginBase):
        OutputModel = TestOutputModel
        
        async def run(self, context):
            pass
            
    registry.register_plugin("test", TestPlugin)
    
    with pytest.raises(ValueError):
        registry.register_plugin("test", TestPlugin)
        
@pytest.mark.asyncio
async def test_plugin_registration_requires_models():
    """Test that plugin registration requires Pydantic models."""
    container = DependencyContainer()
    registry = StepRegistry(container)
    
    class TestPlugin(PluginBase):
        async def run(self, context):
            pass
            
    # Should raise ValueError because plugin has no InputModel or OutputModel
    with pytest.raises(ValueError, match="must define either InputModel or OutputModel"):
        registry.register_plugin("test", TestPlugin)

@pytest.mark.asyncio
async def test_plugin_missing():
    """Test getting plugin with missing registration."""
    container = DependencyContainer()
    registry = StepRegistry(container)
    
    with pytest.raises(ValueError):
        registry.getPlugin("nonexistent") 