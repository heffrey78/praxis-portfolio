from ..plugin_base import PluginBase
from ..context import AVCTContext

class AudioExtractorPlugin(PluginBase):
    requirements = ["video_path"]
    outputs = ["audio_path"]

    def run(self, context: AVCTContext) -> None:
        self.validate_requirements(context)
        
        # Mock audio extraction by creating a path
        video_path = context["video_path"]
        # In a real implementation, we would extract audio from video_path
        context["audio_path"] = video_path.replace(".mp4", ".mp3")
