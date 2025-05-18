import pytest
from pathlib import Path
import json
from unittest.mock import Mock, patch
from src.core.context import PipelineContext
from src.core.dependency_container import DependencyContainer
from src.core.orchestrator import PipelineOrchestrator
from src.core.dag_executor import DAGExecutionError
from src.core.pipeline_definition import StepConfig, StepConnections

@pytest.fixture
def temp_artifacts_dir(tmp_path):
    """Create a temporary artifacts directory."""
    return tmp_path

@pytest.fixture
def container(temp_artifacts_dir):
    """Create a test dependency container."""
    return DependencyContainer({
        "artifacts_dir": str(temp_artifacts_dir),
        "mock_mode": True  # Enable mock mode for all plugins
    })

@pytest.fixture
def mock_whisper_result():
    """Create a mock whisper transcription result."""
    return {
        "text": "This is a test transcription.",
        "segments": [
            {"start": 0, "end": 2, "text": "This is"},
            {"start": 2, "end": 4, "text": "a test transcription."}
        ]
    }

@pytest.fixture
def mock_openai_response():
    """Create a mock OpenAI API response."""
    return {
        "content": json.dumps({
            "summary": "Test summary",
            "key_points": ["Point 1", "Point 2"],
            "questions": ["Question 1?", "Question 2?"]
        })
    }

# @pytest.mark.asyncio
# async def test_youtube_batch_pipeline_single_video(container, mock_whisper_result, mock_openai_response):
#     """Test the pipeline with a single video URL."""
#     # Create context with single video URL
#     context = PipelineContext(
#         task_id="test_task",
#         artifact_manager=container.get_artifact_manager()
#     )
#     context["video_urls"] = ["mock://test_video_1"]  # Use mock URL
    
#     # Create test files
#     artifacts_dir = Path(context.artifacts_dir)
#     (artifacts_dir / "video_0.mp4").touch()
#     (artifacts_dir / "audio_0.mp3").touch()
#     (artifacts_dir / "combined_transcript.txt").write_text("Test transcript")
    
#     # Mock external dependencies
#     with patch("src.plugins.source.multi_video_download.MultiVideoDownloadPlugin.run") as mock_download_plugin, \
#          patch("src.plugins.transform.multi_audio_extract.MultiAudioExtractPlugin.run") as mock_audio_plugin, \
#          patch("whisper.load_model") as mock_load_model, \
#         # Setup mock download plugin
#         async def mock_download_run(ctx):
#             ctx["video_paths"] = [str(artifacts_dir / "video_0.mp4")]
#             ctx["video_metadata"] = [{
#                 "title": "Test Video",
#                 "duration": 120,
#                 "view_count": 1000,
#                 "uploader": "Test User"
#             }]
#         mock_download_plugin.side_effect = mock_download_run
        
#         # Setup mock audio plugin
#         async def mock_audio_run(ctx):
#             ctx["audio_paths"] = [str(artifacts_dir / "audio_0.mp3")]
#             ctx["audio_metadata"] = [{
#                 "format": "mp3",
#                 "duration": 120,
#                 "source": str(artifacts_dir / "video_0.mp4")
#             }]
#         mock_audio_plugin.side_effect = mock_audio_run
        
#         # Setup Whisper mock
#         mock_model = Mock()
#         mock_model.transcribe.return_value = mock_whisper_result
#         mock_load_model.return_value = mock_model
        
#         # Setup OpenAI mock
#         mock_chat.return_value = mock_openai_response
        
#         # Get pipeline definition and run
#         orchestrator = PipelineOrchestrator(container)
#         pipeline_def = orchestrator.pipeline_definitions["youtube_batch_analysis"]
#         await orchestrator.runPipeline(context, pipeline_def)
        
#         # Verify core flow artifacts
#         assert (artifacts_dir / "video_0.mp4").exists()  # From multi_video_download
#         assert (artifacts_dir / "audio_0.mp3").exists()  # From multi_audio_extract
#         assert (artifacts_dir / "combined_transcript.txt").exists()  # From transcripts_merge
        
#         # Verify analysis artifacts
#         assert (artifacts_dir / "summary.json").exists()
#         assert (artifacts_dir / "overview.json").exists()
#         assert (artifacts_dir / "qa_pairs.json").exists()
        
#         # Verify context has all expected outputs
#         assert "video_paths" in context
#         assert "audio_paths" in context
#         assert "transcript" in context
#         assert "summary" in context
#         assert "overview" in context
#         assert "qa_pairs" in context

# @pytest.mark.asyncio
# async def test_youtube_batch_pipeline_multiple_videos(container, mock_whisper_result, mock_openai_response):
#     """Test the pipeline with multiple video URLs."""
#     # Create context with multiple video URLs
#     context = PipelineContext(
#         task_id="test_task",
#         artifact_manager=container.get_artifact_manager()
#     )
#     context["video_urls"] = [
#         "mock://test_video_1",
#         "mock://test_video_2"
#     ]
    
#     # Create test files
#     artifacts_dir = Path(context.artifacts_dir)
#     for i in range(2):
#         (artifacts_dir / f"video_{i}.mp4").touch()
#         (artifacts_dir / f"audio_{i}.mp3").touch()
#         (artifacts_dir / f"transcript_{i}.txt").write_text(f"Test transcript {i}")
#     (artifacts_dir / "combined_transcript.txt").write_text("Combined test transcript")
    
#     # Mock external dependencies
#     with patch("src.plugins.source.multi_video_download.MultiVideoDownloadPlugin.run") as mock_download_plugin, \
#          patch("src.plugins.transform.multi_audio_extract.MultiAudioExtractPlugin.run") as mock_audio_plugin, \
#          patch("whisper.load_model") as mock_load_model, \
#         # Setup mock download plugin
#         async def mock_download_run(ctx):
#             ctx["video_paths"] = [
#                 str(artifacts_dir / "video_0.mp4"),
#                 str(artifacts_dir / "video_1.mp4")
#             ]
#             ctx["video_metadata"] = [
#                 {
#                     "title": f"Test Video {i}",
#                     "duration": 120,
#                     "view_count": 1000,
#                     "uploader": "Test User"
#                 }
#                 for i in range(2)
#             ]
#         mock_download_plugin.side_effect = mock_download_run
        
#         # Setup mock audio plugin
#         async def mock_audio_run(ctx):
#             ctx["audio_paths"] = [
#                 str(artifacts_dir / "audio_0.mp3"),
#                 str(artifacts_dir / "audio_1.mp3")
#             ]
#             ctx["audio_metadata"] = [
#                 {
#                     "format": "mp3",
#                     "duration": 120,
#                     "source": str(artifacts_dir / f"video_{i}.mp4")
#                 }
#                 for i in range(2)
#             ]
#         mock_audio_plugin.side_effect = mock_audio_run
        
#         # Setup Whisper mock
#         mock_model = Mock()
#         mock_model.transcribe.return_value = mock_whisper_result
#         mock_load_model.return_value = mock_model
        
#         # Setup OpenAI mock
#         mock_chat.return_value = mock_openai_response
        
#         # Get pipeline definition and run
#         orchestrator = PipelineOrchestrator(container)
#         pipeline_def = orchestrator.pipeline_definitions["youtube_batch_analysis"]
#         await orchestrator.runPipeline(context, pipeline_def)
        
#         # Verify number of outputs matches input
#         assert len(context["video_paths"]) == 2
#         assert len(context["audio_paths"]) == 2
        
#         # Verify individual files exist
#         for i in range(2):
#             assert (artifacts_dir / f"video_{i}.mp4").exists()
#             assert (artifacts_dir / f"audio_{i}.mp3").exists()
#             assert (artifacts_dir / f"transcript_{i}.txt").exists()
        
#         # Verify merged outputs
#         assert (artifacts_dir / "combined_transcript.txt").exists()
#         assert (artifacts_dir / "summary.json").exists()
#         assert (artifacts_dir / "overview.json").exists()
#         assert (artifacts_dir / "qa_pairs.json").exists()

@pytest.mark.asyncio
async def test_youtube_batch_pipeline_error_handling(container):
    """Test pipeline error handling with invalid input."""
    context = PipelineContext(
        task_id="test_task",
        artifact_manager=container.get_artifact_manager()
    )
    context["video_urls"] = []  # Empty list should fail
    
    orchestrator = PipelineOrchestrator(container)
    pipeline_def = orchestrator.pipeline_definitions["youtube_batch_analysis"]
    
    with pytest.raises(DAGExecutionError) as exc_info:
        await orchestrator.runPipeline(context, pipeline_def)
    assert "video_urls cannot be empty" in str(exc_info.value)

@pytest.mark.asyncio
async def test_youtube_batch_pipeline_partial_failure(container, mock_whisper_result):
    """Test pipeline continues on non-critical step failures."""
    context = PipelineContext(
        task_id="test_task",
        artifact_manager=container.get_artifact_manager()
    )
    context["video_urls"] = ["mock://test_video_1"]
    
    # Create test files
    artifacts_dir = Path(context.artifacts_dir)
    (artifacts_dir / "video_0.mp4").touch()
    (artifacts_dir / "audio_0.mp3").touch()
    (artifacts_dir / "combined_transcript.txt").write_text("Test transcript")
    
    # Mock external dependencies
    with patch("src.plugins.source.multi_video_download.MultiVideoDownloadPlugin.run") as mock_download_plugin, \
         patch("src.plugins.transform.multi_audio_extract.MultiAudioExtractPlugin.run") as mock_audio_plugin, \
         patch("whisper.load_model") as mock_load_model, \
         patch("src.plugins.transform.content_qa.ContentQAPlugin.run") as mock_qa_run, \
         patch("src.plugins.transform.multi_audio_transcribe.MultiAudioTranscribePlugin.run") as mock_transcribe_plugin, \
         patch("src.plugins.transform.transcripts_merge.TranscriptsMergePlugin.run") as mock_merge_plugin, \
         patch("src.plugins.transform.content_summarize.ContentSummarizePlugin.run") as mock_summarize_plugin, \
         patch("src.plugins.transform.content_overview.ContentOverviewPlugin.run") as mock_overview_plugin, \
         patch("src.plugins.transform.chapter_detect.ChapterDetectPlugin.run") as mock_chapter_plugin:
        
        # Setup mock download plugin
        async def mock_download_run(context):
            # Align with MultiVideoDownloadPlugin outputs
            context["video_files"] = [str(artifacts_dir / "video_0.mp4")]
            context["video_metadata"] = [{
                "title": "Test Video",
                "duration": 120,
                "view_count": 1000,
                "uploader": "Test User"
            }]
        mock_download_plugin.side_effect = mock_download_run
        
        # Setup mock audio plugin
        async def mock_audio_run(context):
            # Align with MultiAudioExtractPlugin outputs
            context["audio_files"] = [str(artifacts_dir / "audio_0.mp3")]
            context["audio_metadata"] = [{
                "format": "mp3",
                "duration": 120,
                "source": str(artifacts_dir / "video_0.mp4")
            }]
        mock_audio_plugin.side_effect = mock_audio_run
        
        # Setup mock transcribe plugin
        async def mock_transcribe_run(context):
            transcript_file = artifacts_dir / "transcript_0.txt"
            transcript_file.write_text("Test transcript content")
            # Align with MultiAudioTranscribePlugin outputs
            context["transcripts"] = [
                {
                    "text": "Test transcript content",
                    "audio_file": str(artifacts_dir / "audio_0.mp3"),
                    "segments": mock_whisper_result["segments"]
                }
            ]
            # Set the metadata output key
            context["metadata"] = {"model": "mock_whisper", "language": None}
            # Remove partial_transcripts as it's not in outputs
            # context["partial_transcripts"] = context["transcripts"]
        mock_transcribe_plugin.side_effect = mock_transcribe_run
        
        # Setup mock merge plugin
        async def mock_merge_run(context):
            # Align with TranscriptsMergePlugin outputs
            context["transcript"] = "Combined transcript content"
            context["transcript_path"] = str(artifacts_dir / "combined_transcript.txt")
            context["merge_metadata"] = {"source_count": 1, "timestamp": "2023-01-01T00:00:00"}
            # Remove extra 'text' key if not needed downstream or handled by compatibility
            # context["text"] = context["transcript"]
        mock_merge_plugin.side_effect = mock_merge_run
        
        # Setup summarize plugin - fix signature to match what PluginInvoker expects
        async def mock_summarize_run(context, **kwargs):
            context["summary"] = "This is a test summary of the content."
            context["key_points"] = ["Point 1", "Point 2"]
        mock_summarize_plugin.side_effect = mock_summarize_run
        
        # Setup overview plugin - fix signature to match what PluginInvoker expects
        async def mock_overview_run(context, **kwargs):
            context["overview"] = {
                "title": "Test Title",
                "sections": [{"title": "Section 1", "content": "Section 1 content"}]
            }
        mock_overview_plugin.side_effect = mock_overview_run
        
        # Setup chapter detection plugin - fix signature to match what PluginInvoker expects
        async def mock_chapter_run(context, **kwargs):
            context["chapters"] = [
                {"title": "Chapter 1", "start": 0, "end": 60},
                {"title": "Chapter 2", "start": 60, "end": 120}
            ]
        mock_chapter_plugin.side_effect = mock_chapter_run
        
        # Setup Whisper mock
        mock_model = Mock()
        mock_model.transcribe.return_value = mock_whisper_result
        mock_load_model.return_value = mock_model
        
        # Setup QA plugin to fail
        mock_qa_run.side_effect = Exception("QA generation failed")
        
        # Run pipeline
        orchestrator = PipelineOrchestrator(container)
        pipeline_def = orchestrator.pipeline_definitions["youtube_batch_analysis"]
        await orchestrator.runPipeline(context, pipeline_def)
        
        # Core outputs should exist
        assert "transcript" in context
        assert "summary" in context
        # QA should have failed but pipeline completed
        assert "qa_pairs" not in context 

@pytest.mark.asyncio
async def test_youtube_batch_pipeline_explicit_connection(container):
    """Test the pipeline with explicit connection for summarize.text."""