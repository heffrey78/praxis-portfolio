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