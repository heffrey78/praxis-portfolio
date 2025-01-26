import pytest
from pathlib import Path
from avct.core.plugin_discovery import PluginDiscovery
from avct.plugins.plugin_base import PluginBase
from avct.plugins.source.video_download import VideoDownloadPlugin
from avct.plugins.source.web_scrape import WebScrapePlugin
from avct.plugins.transform.audio_extract import AudioExtractPlugin

def test_plugin_discovery():
    """Test that plugin discovery finds all available plugins."""
    # Get the plugins directory path
    plugin_root = Path(__file__).parent.parent / "plugins"
    discovery = PluginDiscovery(plugin_root)
    
    # Discover plugins
    plugins = discovery.discover_plugins()
    
    # Verify we found the expected plugins
    assert "video_download" in plugins
    assert "web_scrape" in plugins
    assert "audio_extract" in plugins
    
    # Verify the plugin classes are correct
    assert plugins["video_download"] == VideoDownloadPlugin
    assert plugins["web_scrape"] == WebScrapePlugin
    assert plugins["audio_extract"] == AudioExtractPlugin
    
    # Verify all discovered plugins inherit from PluginBase
    for plugin_class in plugins.values():
        assert issubclass(plugin_class, PluginBase)
        assert plugin_class is not PluginBase

def test_plugin_type_descriptions():
    """Test that plugins provide descriptions for their types."""
    # Get the plugins directory path
    plugin_root = Path(__file__).parent.parent / "plugins"
    discovery = PluginDiscovery(plugin_root)
    
    # Discover plugins
    plugins = discovery.discover_plugins()
    
    # Check that each plugin has descriptions for its types
    for name, plugin_class in plugins.items():
        # Each input type should have a description
        for input_type in plugin_class.INPUT_TYPES:
            assert input_type in plugin_class.TYPE_DESCRIPTIONS, \
                f"Plugin {name} missing description for input type {input_type}"
        
        # Each output type should have a description
        for output_type in plugin_class.OUTPUT_TYPES:
            assert output_type in plugin_class.TYPE_DESCRIPTIONS, \
                f"Plugin {name} missing description for output type {output_type}"
                
        # Descriptions should be strings
        for type_name, description in plugin_class.TYPE_DESCRIPTIONS.items():
            assert isinstance(description, str), \
                f"Plugin {name} has non-string description for type {type_name}"
            assert description, \
                f"Plugin {name} has empty description for type {type_name}" 