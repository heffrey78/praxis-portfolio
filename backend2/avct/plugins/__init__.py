from .source.video_download import VideoDownloadPlugin
from .source.web_scrape import WebScrapePlugin
from .transform.audio_extract import AudioExtractPlugin
from .transform.audio_transcribe import AudioTranscribePlugin
from .transform.content_summarize import ContentSummarizePlugin
from .transform.content_overview import ContentOverviewPlugin
from .transform.chapter_detect import ChapterDetectPlugin
from .transform.content_qa import ContentQAPlugin

def register_plugins(registry):
    """Register all plugins with the registry."""
    registry.register_plugin("source.video_download", VideoDownloadPlugin)
    registry.register_plugin("source.web_scrape", WebScrapePlugin)
    registry.register_plugin("transform.audio_extract", AudioExtractPlugin)
    registry.register_plugin("transform.audio_transcribe", AudioTranscribePlugin)
    registry.register_plugin("transform.content_summarize", ContentSummarizePlugin)
    registry.register_plugin("transform.content_overview", ContentOverviewPlugin)
    registry.register_plugin("transform.chapter_detect", ChapterDetectPlugin)
    registry.register_plugin("transform.content_qa", ContentQAPlugin)
