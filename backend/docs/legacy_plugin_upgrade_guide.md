# Legacy Plugin Upgrade Guide

This document lists plugins identified as using the older "legacy" architecture and provides a guide on how to upgrade them to the modern Pydantic-based architecture. Upgrading to the modern architecture improves type safety, clarity, and maintainability.

## Identified Legacy Plugins

The following plugins have been identified as following the legacy pattern (primarily using `requirements` and `outputs` string lists for their interface rather than Pydantic models):

*   `backend/src/plugins/source/video_open.py` (VideoOpenPlugin)
*   `backend/src/plugins/source/multi_feed_reader.py` (MultiFeedReaderPlugin)
*   `backend/src/plugins/source/multi_video_download.py` (MultiVideoDownloadPlugin)
*   `backend/src/plugins/source/pdf_to_markdown.py` (PdfToMarkdownPlugin)
*   `backend/src/plugins/source/video_download.py` (VideoDownloadPlugin)
*   `backend/src/plugins/source/audio_open.py` (AudioOpenPlugin)
*   `backend/src/plugins/source/git_diff_handling.py` (GitDiffHandlingPlugin)
*   `backend/src/plugins/source/load_transcript.py` (LoadTranscriptPlugin)
*   `backend/src/plugins/transform/chapter_detect.py` (ChapterDetectPlugin)
*   `backend/src/plugins/transform/content_overview.py` (ContentOverviewPlugin)
*   `backend/src/plugins/transform/multi_audio_transcribe.py` (MultiAudioTranscribePlugin)
*   `backend/src/plugins/transform/nano_editor.py` (NanoEditorPlugin)
*   `backend/src/plugins/transform/text_categorizer.py` (TextCategorizerPlugin)
*   `backend/src/plugins/transform/transcripts_merge.py` (TranscriptsMergePlugin)
*   `backend/src/plugins/transform/multi_audio_extract.py` (MultiAudioExtractPlugin)
*   `backend/src/plugins/transform/documentation_updater.py` (DocumentationUpdaterPlugin)
*   `backend/src/plugins/transform/commit_message_generation.py` (CommitMessageGenerationPlugin)
*   `backend/src/plugins/transform/commit_confirmation.py` (CommitConfirmationPlugin)
*   `backend/src/plugins/transform/madlibs_generator/plugin.py` (MadlibsGeneratorPlugin)
*   `backend/src/plugins/transform/madlibs_processor/plugin.py` (MadlibsProcessorPlugin)
*   `backend/src/plugins/flow/loop_controller/plugin.py` (LoopControllerPlugin)
*   `backend/src/plugins/interaction/display_message.py` (DisplayMessagePlugin)

## Understanding Legacy vs. Modern Plugin Architecture

### Legacy Plugins

*   **Interface Definition:** Use class attributes `requirements: List[str]` (to declare expected input keys from the `PipelineContext`) and `outputs: List[str]` (to declare keys they will set in the `PipelineContext`).
*   **`run` Method Signature:** Typically `run(self, context: PipelineContext)` or `async def run(self, context: PipelineContext)`.
*   **Data Handling:**
    *   Inputs are retrieved directly from the context: `value = context.get("input_key")`.
    *   Outputs are set directly into the context: `context.set("output_key", result_value)`.
    *   Configuration is often handled manually within `__init__` or by fetching from `context.get_config()`.
*   **Type Safety:** Relies on correct key naming and manual type checking, offering less compile-time or runtime type safety for I/O.

### Modern Plugins

*   **Interface Definition:** Utilize Pydantic models for clear and type-safe contracts.
    *   `InputModel: Type[BaseModel]`
    *   `OutputModel: Type[BaseModel]`
    *   `ConfigModel: Type[BaseModel]` (for plugin-specific configuration)
*   **`run` Method Signature:** Typically `async def run(self, inputs: YourInputModel, context: PipelineContext) -> YourOutputModel:` (or synchronous `def run(...)`).
*   **Data Handling:**
    *   Input data is passed as a Pydantic model instance (`inputs`). Access fields like `inputs.my_field`.
    *   The `run` method returns an instance of the `OutputModel`. The framework handles placing this into the context.
    *   Configuration (defined in `ConfigModel`) is automatically parsed and made available as `self.cfg` (an instance of your `ConfigModel`).
*   **Type Safety:** Pydantic provides robust validation for inputs, outputs, and configurations, leading to more reliable plugins.
*   **Discoverability & Tooling:** Clear Pydantic schemas make plugins easier to understand, integrate, and for tools (like the CLI or UI) to interact with.

For detailed guidelines on modern plugin development, refer to the `praxis-plugin-development` rule.

## Steps to Upgrade a Legacy Plugin to Modern Architecture

Let's use a simplified version of `VideoDownloadPlugin` as an example.

**1. Identify Inputs, Outputs, and Configuration**

*   **Legacy `VideoDownloadPlugin` (Conceptual):**
    *   `requirements = ["video_url"]`
    *   `outputs = ["video_path", "video_metadata"]`
    *   Might have implicit config like a default download directory.

**2. Define Pydantic Models**

Create a `models.py` file within the plugin's directory (e.g., `backend/src/plugins/source/video_download/models.py`).

```python
# backend/src/plugins/source/video_download/models.py
from typing import Dict, Any
from pydantic import BaseModel, Field, HttpUrl

class VideoDownloadInput(BaseModel):
    video_url: HttpUrl = Field(description="The URL of the video to download.")

class VideoDownloadOutput(BaseModel):
    video_path: str = Field(description="The local file path of the downloaded video.")
    video_metadata: Dict[str, Any] = Field(default_factory=dict, description="Metadata associated with the downloaded video.")

class VideoDownloadConfig(BaseModel):
    download_directory: str = Field(default="artifacts/downloads/videos", description="Directory to save downloaded videos relative to artifact root.")
    mock_mode: bool = Field(default=False, description="If true, simulates download without actual network activity.")

```

**3. Update the Plugin Class**

Modify the plugin file (e.g., `backend/src/plugins/source/video_download/plugin.py`).

*   **Before (Legacy Sketch):**
    ```python
    # backend/src/plugins/source/video_download.py (Legacy)
    from src.core.plugin_base import PluginBase
    from src.core.context import PipelineContext

    class VideoDownloadPlugin(PluginBase):
        name = "video_download"
        description = "Downloads a video from a given URL (Legacy)."
        requirements = ["video_url"]
        outputs = ["video_path", "video_metadata"]

        async def run(self, context: PipelineContext):
            video_url = context.get("video_url")
            # ... download logic ...
            # Assume download_dir is hardcoded or from a general config
            video_path_on_disk = f"artifacts/downloads/videos/{video_url.split('/')[-1]}" # Simplified
            video_meta = {"duration": 120, "source_url": str(video_url)}

            context.set("video_path", video_path_on_disk)
            context.set("video_metadata", video_meta)
            # Legacy plugins might return a dict or nothing, relying on context.set
            return {"video_path": video_path_on_disk, "video_metadata": video_meta}
    ```

*   **After (Modern):**
    ```python
    # backend/src/plugins/source/video_download/plugin.py (Modern)
    import os
    import logging
    from typing import Type
    from pydantic import BaseModel
    from pathlib import Path

    from src.core.plugin_base import PluginBase
    from src.core.context import PipelineContext
    # Assuming models.py is in the same directory
    from .models import VideoDownloadInput, VideoDownloadOutput, VideoDownloadConfig

    logger = logging.getLogger(__name__)

    class VideoDownloadPlugin(PluginBase):
        name = "video_download"
        description = "Downloads a video from a given URL."
        InputModel: Type[BaseModel] = VideoDownloadInput
        OutputModel: Type[BaseModel] = VideoDownloadOutput
        ConfigModel: Type[BaseModel] = VideoDownloadConfig

        async def run(self, inputs: VideoDownloadInput, context: PipelineContext) -> VideoDownloadOutput:
            logger.info(f"Attempting to download video from: {inputs.video_url}")
            
            # Access configuration via self.cfg
            # The base artifact directory is context.artifacts_dir
            # We construct a path relative to that for the plugin's specific output.
            target_dir = Path(context.artifacts_dir) / self.cfg.download_directory
            
            # Ensure the target directory exists
            target_dir.mkdir(parents=True, exist_ok=True)

            # Simplified file naming
            file_name = str(inputs.video_url).split('/')[-1]
            if not file_name:
                file_name = "downloaded_video.mp4"
            video_path_on_disk = target_dir / file_name

            if self.cfg.mock_mode:
                logger.warning("Mock mode enabled. Simulating video download.")
                # Create a dummy file for mock mode
                with open(video_path_on_disk, "w") as f:
                    f.write(f"Mock video content for {inputs.video_url}")
                video_meta = {"duration_seconds": 0, "source_url": str(inputs.video_url), "size_bytes": 0, "mocked": True}
                # Save as an artifact (optional, but good practice for discoverability)
                # The path returned in OutputModel should be relative to context.artifacts_dir
                # or an absolute path if that's the contract. Here, we make it relative for consistency.
                relative_video_path = video_path_on_disk.relative_to(Path(context.artifacts_dir))
                context.save_artifact(str(relative_video_path), "video_file", data_to_save=f"Mock content for {inputs.video_url}")

            else:
                # Replace with actual download logic (e.g., using httpx, aiohttp)
                # For this example, we'll simulate a download
                logger.info(f"Simulating download to: {video_path_on_disk}")
                with open(video_path_on_disk, "w") as f:
                    f.write(f"Simulated downloaded content for {inputs.video_url}")
                video_meta = {"duration_seconds": 120, "source_url": str(inputs.video_url), "size_bytes": 1024*1024*5, "mocked": False} # Example metadata
                
                relative_video_path = video_path_on_disk.relative_to(Path(context.artifacts_dir))
                # Actual data would be saved by the download library directly to video_path_on_disk
                # context.save_artifact might be used for metadata or if the file path itself isn't the direct output.

            logger.info(f"Video 'downloaded' to {video_path_on_disk}")
            
            # The path returned in the OutputModel should be meaningful.
            # If it's a path within the task's artifact directory, returning it relative to the artifact root
            # can be useful. Or return an absolute path if that is the plugin's contract.
            # Here, we return the path relative to the task's artifact directory.
            output_video_path = str(video_path_on_disk.relative_to(Path(context.artifacts_dir)))

            return VideoDownloadOutput(video_path=output_video_path, video_metadata=video_meta)

    ```

**4. Create `__init__.py` (if it doesn't exist or needs updating)**

Ensure the plugin is discoverable by creating/updating `backend/src/plugins/source/video_download/__init__.py`:

```python
# backend/src/plugins/source/video_download/__init__.py
from .plugin import VideoDownloadPlugin

__all__ = ["VideoDownloadPlugin"]
```
If `models.py` is separate, it does not need to be in `__all__`.

**5. Testing**

*   Write unit tests for the new Pydantic models (e.g., testing validation).
*   Write unit tests for the plugin, mocking any external calls (like actual downloads) and the `PipelineContext`.
    *   Test input validation handled by Pydantic.
    *   Test config handling.
    *   Test the `run` method logic.
    *   Test output validation.

## General Recommendations for Upgrading

*   **Directory Structure:** Modern plugins often benefit from a dedicated subdirectory (e.g., `backend/src/plugins/category/plugin_name/`) containing `plugin.py`, `models.py`, and an `__init__.py`. This is good practice as outlined in `docs/development.md`.
*   **Asynchronous Operations:** If your plugin performs I/O operations (network requests, file system access), use `async def run(...)` and ensure your I/O calls are asynchronous (e.g., using `aiohttp`, `aiofiles`). For CPU-bound work in an async plugin, use `await asyncio.to_thread(...)`.
*   **Configuration:** Leverage `ConfigModel` for any configurable aspects of your plugin. The framework automatically parses the `config` block from the pipeline YAML and instantiates your `ConfigModel`, making it available as `self.cfg` within your plugin instance.
*   **Error Handling:** Raise specific exceptions (e.g., from `src.core.errors` if defined, or standard Python exceptions like `ValueError`, `IOError`) for failures. Pydantic handles input/output validation errors automatically by raising `ValidationError`. Ensure your plugin catches and handles or appropriately re-raises exceptions that occur during its logic. Refer to `docs/development.md` for notes on critical paths and error handling in the broader system.
*   **Logging:** Use the standard `logging` module. Get a logger instance with `logger = logging.getLogger(__name__)`. Log important events, decisions, and errors.
*   **Artifacts:** If the plugin produces files, save them using `context.save_artifact("path/relative/to/artifact_root/filename.ext", "logical_artifact_name")`. The paths in your `OutputModel` should be clear about whether they are absolute or relative to the artifact directory.
*   **Type Hinting:** Consistently use Python type hints for all method signatures and important variables, as emphasized in `docs/development.md`. This improves code readability and allows for static analysis.
*   **Pure Functions:** For complex logic within your `run` method, consider extracting it into pure functions (functions that don't have side effects and return values based only on their inputs). This makes the logic easier to test and reason about, a principle highlighted in `docs/development.md` under "Functional Plugin Architecture".

## Enhanced Testing Strategy for Upgraded Plugins

Upgrading a plugin is a great opportunity to establish robust testing. Refer to `docs/testing.md` for comprehensive testing guidelines. For an upgraded plugin, focus on:

### 1. Unit Tests (Primary Focus)

*   **Test Organization:** Place tests in a parallel structure, e.g., `tests/plugins/source/test_video_download.py`.
*   **AAA Pattern:** Structure your tests using the Arrange-Act-Assert pattern.
*   **Pydantic Model Testing:**
    *   Test successful instantiation of `InputModel`, `OutputModel`, and `ConfigModel` with valid data.
    *   Test validation errors with invalid data (e.g., wrong types, missing required fields).
*   **Plugin Instantiation:**
    *   Test plugin instantiation with default configuration.
    *   Test plugin instantiation with various valid and invalid (if applicable) configurations passed to `ConfigModel`.
*   **`run` Method Logic:** This is the core of your plugin testing.
    *   **Mocking:**
        *   Use `pytest-mock` (or `unittest.mock`) extensively.
        *   **Mock `PipelineContext`**: Create a fixture or a helper function to provide a mock `PipelineContext`. This mock should allow you to:
            *   Simulate `context.get()` if your plugin (even if modern) needs to access fallback values.
            *   Verify calls to `context.save_artifact()`.
            *   Verify calls to `context.log()`.
            *   Set `context.artifacts_dir`.
            *   Simulate `context.get_provider()` if your plugin uses specific AI providers.
        *   **Mock External Services/Libraries:** If your plugin calls external APIs, databases, or libraries (like `yt_dlp` in the example), mock these interactions to ensure your tests are fast, isolated, and deterministic.
    *   **Happy Path:** Test the plugin with valid inputs and configurations, ensuring:
        *   The correct logic is executed.
        *   The `run` method returns the expected `OutputModel` instance with correct data.
        *   Any expected side effects (like calls to `context.save_artifact`) occur.
    *   **Edge Cases:** Test boundary conditions (e.g., empty strings if allowed, zero values, very large values if relevant).
    *   **Error Handling:**
        *   Test how the plugin behaves when provided with invalid data that might pass initial Pydantic validation but cause issues in the core logic.
        *   Test expected exceptions are raised for specific error conditions (e.g., simulated network failure, file not found).
    *   **Configuration Variations:** If `self.cfg` affects the plugin's behavior (e.g., `mock_mode` in the example), test these different behaviors.
*   **Asynchronous Testing:** If your `run` method is `async`, use `@pytest.mark.asyncio` for your test functions.

### 2. Integration Tests (Optional, but Recommended for Complex Plugins)

*   While unit tests are primary, for plugins with complex interactions or critical file system operations, a limited set of integration tests can be valuable.
*   These might involve real (but temporary) file system operations using `pytest`'s `tmp_path` fixture.
*   Avoid hitting real external services in automated tests.

### Example Snippet for Mocking Context (Conceptual)

```python
# In your test file, e.g., tests/plugins/source/test_video_download.py
import pytest
from unittest.mock import MagicMock, AsyncMock # AsyncMock for async methods

@pytest.fixture
def mock_pipeline_context(tmp_path):
    context = MagicMock(spec=PipelineContext) # Use spec for better mocking
    context.artifacts_dir = str(tmp_path)
    context.log = MagicMock()
    context.save_artifact = MagicMock()
    # If run is async and calls async context methods, use AsyncMock for those
    # context.some_async_method = AsyncMock(return_value=...) 
    return context

# Example Test
@pytest.mark.asyncio
async def test_video_download_plugin_run_happy_path(mock_pipeline_context, mocker):
    # Arrange
    # Mock external download library if VideoDownloadPlugin uses one
    # mock_download_function = mocker.patch('your_project.plugins.source.video_download.actual_download_lib.download_video', new_callable=AsyncMock)
    # mock_download_function.return_value = ("/path/to/mock_video.mp4", {"size": 100})

    plugin_config_data = {"mock_mode": True, "download_directory": "test_vids"}
    plugin = VideoDownloadPlugin(config=plugin_config_data)
    
    input_data = VideoDownloadInput(video_url="http://example.com/video.mp4")

    # Act
    output = await plugin.run(inputs=input_data, context=mock_pipeline_context)

    # Assert
    assert isinstance(output, VideoDownloadOutput)
    assert "video.mp4" in output.video_path
    assert output.video_metadata["mocked"] is True
    mock_pipeline_context.save_artifact.assert_called_once()
    # Add more assertions based on expected behavior
```

By following these steps, you can incrementally upgrade legacy plugins, making the Praxis system more robust, maintainable, and easier to develop for. 