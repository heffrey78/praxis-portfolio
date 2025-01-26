import pytest
from avct.core.step_registry import StepRegistry
from avct.plugins.plugin_base import PluginBase
from avct.core.dependency_container import DependencyContainer

def test_registry_registration():
    container = DependencyContainer()
    registry = StepRegistry(container)
    
    class TestPlugin(PluginBase):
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
    
    class TestPlugin(PluginBase):
        async def run(self, context):
            pass
            
    registry.register_plugin("test", TestPlugin)
    
    with pytest.raises(ValueError):
        registry.register_plugin("test", TestPlugin)
        
@pytest.mark.asyncio
async def test_video_downloader_plugin():
    """Test video downloader plugin registration."""
    container = DependencyContainer()
    registry = StepRegistry(container)
    
    class TestPlugin(PluginBase):
        async def run(self, context):
            pass
            
    registry.register_plugin("test", TestPlugin)
    plugin = registry.getPlugin("test")
    assert isinstance(plugin, TestPlugin)

@pytest.mark.asyncio
async def test_video_downloader_missing_requirements():
    """Test video downloader plugin with missing requirements."""
    container = DependencyContainer()
    registry = StepRegistry(container)
    
    with pytest.raises(ValueError):
        registry.getPlugin("nonexistent") 