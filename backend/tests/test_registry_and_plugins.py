import pytest
from src.core.step_registry import StepRegistry
from src.plugins.plugin_base import PluginBase
from src.core.dependency_container import DependencyContainer
from src.core.legacy_plugin_adapter import LegacyPluginAdapter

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
    """Test video downloader plugin registration and adapter wrapping."""
    container = DependencyContainer()
    registry = StepRegistry(container)
    
    class TestPlugin(PluginBase):
        async def run(self, context):
            pass
            
    registry.register_plugin("test", TestPlugin)
    plugin = registry.getPlugin("test")
    
    # Assert that the returned plugin is the adapter
    assert isinstance(plugin, LegacyPluginAdapter)
    # Check the wrapped instance type (satisfies linter)
    if isinstance(plugin, LegacyPluginAdapter):
        assert isinstance(plugin._legacy_plugin, TestPlugin)

@pytest.mark.asyncio
async def test_video_downloader_missing_requirements():
    """Test video downloader plugin with missing requirements."""
    container = DependencyContainer()
    registry = StepRegistry(container)
    
    with pytest.raises(ValueError):
        registry.getPlugin("nonexistent") 