import pytest
import asyncio
from pathlib import Path
from unittest.mock import MagicMock, patch

from src.plugins.utility.log_view.plugin import LogViewPlugin, PluginExecutionError
from src.plugins.utility.log_view.models import LogViewInput, LogViewOutput, LogViewConfig
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager

# Helper to create a LogViewPlugin instance with mock dependencies
def create_log_view_plugin(config_dict=None):
    mock_artifact_manager = MagicMock(spec=ArtifactManager)
    return LogViewPlugin(artifact_manager=mock_artifact_manager, config=config_dict or {})

@pytest.fixture
def temp_log_dir(tmp_path: Path) -> Path:
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    return log_dir

@pytest.fixture
def plugin_config(temp_log_dir: Path) -> LogViewConfig:
    # Important: log_directory should be relative to the workspace root (cwd for tests)
    # or an absolute path. For testing, using tmp_path makes it absolute and controlled.
    return LogViewConfig(log_directory=str(temp_log_dir))

@pytest.fixture
def context(tmp_path: Path) -> PipelineContext:
    # Artifact manager for the context
    task_artifacts_dir = tmp_path / "task_artifacts"
    task_artifacts_dir.mkdir(exist_ok=True)
    artifact_manager = ArtifactManager(base_dir=task_artifacts_dir)
    return PipelineContext(task_id="test_task", artifact_manager=artifact_manager)


@pytest.mark.asyncio
class TestLogViewPlugin:
    async def test_successful_log_retrieval(self, temp_log_dir: Path, plugin_config: LogViewConfig, context: PipelineContext):
        plugin = LogViewPlugin(config=plugin_config.model_dump())
        
        log_file = temp_log_dir / "test_app.log"
        log_content_lines = [f"Line {i}\n" for i in range(10)]
        log_file.write_text("".join(log_content_lines))

        context['log_file_name'] = "test_app.log" # Matches a hypothetical Literal addition if needed
        context['tail_lines'] = "5" # Pass as string, plugin converts

        # Mock Path.cwd() to control the workspace_root for the security check
        with patch('pathlib.Path.cwd', return_value=temp_log_dir.parent):
            output = await plugin.run(context)

        assert isinstance(output, LogViewOutput)
        assert output.log_content == "".join(log_content_lines[5:])
        assert output.lines_returned == 5
        assert output.log_file_name == "test_app.log"
        assert Path(output.file_path_accessed).name == "test_app.log"

    async def test_log_file_not_found(self, plugin_config: LogViewConfig, context: PipelineContext, temp_log_dir: Path):
        plugin = LogViewPlugin(config=plugin_config.model_dump())
        context['log_file_name'] = "non_existent.log"
        context['tail_lines'] = "10"

        with pytest.raises(PluginExecutionError, match="Log file not found"):
            with patch('pathlib.Path.cwd', return_value=temp_log_dir.parent):
                 await plugin.run(context)

    async def test_log_file_shorter_than_tail_lines(self, temp_log_dir: Path, plugin_config: LogViewConfig, context: PipelineContext):
        plugin = LogViewPlugin(config=plugin_config.model_dump())
        log_file = temp_log_dir / "short_app.log"
        log_content_lines = [f"Line {i}\n" for i in range(3)]
        log_file.write_text("".join(log_content_lines))

        context['log_file_name'] = "short_app.log"
        context['tail_lines'] = "10"
        
        with patch('pathlib.Path.cwd', return_value=temp_log_dir.parent):
            output = await plugin.run(context)

        assert output.log_content == "".join(log_content_lines)
        assert output.lines_returned == 3

    async def test_empty_log_file(self, temp_log_dir: Path, plugin_config: LogViewConfig, context: PipelineContext):
        plugin = LogViewPlugin(config=plugin_config.model_dump())
        log_file = temp_log_dir / "empty_app.log"
        log_file.write_text("")

        context['log_file_name'] = "empty_app.log"
        context['tail_lines'] = "10"

        with patch('pathlib.Path.cwd', return_value=temp_log_dir.parent):
            output = await plugin.run(context)
        
        assert output.log_content == ""
        assert output.lines_returned == 0

    async def test_default_tail_lines(self, temp_log_dir: Path, plugin_config: LogViewConfig, context: PipelineContext):
        plugin = LogViewPlugin(config=plugin_config.model_dump())
        log_file = temp_log_dir / "default_tail.log"
        # Create a file with more lines than default (200) to check default
        log_content_lines = [f"Line {i}\n" for i in range(250)] 
        log_file.write_text("".join(log_content_lines))

        context['log_file_name'] = "default_tail.log"
        # tail_lines not provided, should use model default (200)

        with patch('pathlib.Path.cwd', return_value=temp_log_dir.parent):
            output = await plugin.run(context)

        assert output.lines_returned == 200 # Default from LogViewInput model
        assert output.log_content == "".join(log_content_lines[50:])


    async def test_invalid_tail_lines_value(self, temp_log_dir: Path, plugin_config: LogViewConfig, context: PipelineContext):
        plugin = LogViewPlugin(config=plugin_config.model_dump())
        log_file = temp_log_dir / "invalid_tail.log"
        log_content_lines = [f"Line {i}\n" for i in range(10)]
        log_file.write_text("".join(log_content_lines))

        context['log_file_name'] = "invalid_tail.log"
        context['tail_lines'] = "not_an_integer" # Invalid value

        # Should log a warning and use default
        with patch('pathlib.Path.cwd', return_value=temp_log_dir.parent):
            with patch.object(plugin.logger, 'warning') as mock_warning:
                output = await plugin.run(context)
        
        mock_warning.assert_called_once_with("Invalid value for tail_lines 'not_an_integer', using default 200")
        # Since file has 10 lines, and default is 200, it returns 10 lines
        assert output.lines_returned == 10 
        assert output.log_content == "".join(log_content_lines)

    async def test_missing_log_file_name_from_context(self, plugin_config: LogViewConfig, context: PipelineContext, temp_log_dir: Path):
        plugin = LogViewPlugin(config=plugin_config.model_dump())
        # log_file_name is NOT set in context
        context['tail_lines'] = "10"

        with pytest.raises(PluginExecutionError, match="log_file_name is missing from the context."):
            with patch('pathlib.Path.cwd', return_value=temp_log_dir.parent):
                await plugin.run(context)
    
    async def test_path_traversal_attempt_blocked(self, plugin_config: LogViewConfig, context: PipelineContext, temp_log_dir: Path):
        """Test that attempting to access files outside the base_log_dir is blocked."""
        plugin = LogViewPlugin(config=plugin_config.model_dump()) # Normal config
        
        # Workspace root is the parent of temp_log_dir (e.g., /tmp/pytest-XXX)
        # temp_log_dir is effectively /tmp/pytest-XXX/logs
        # base_log_dir in plugin will be /tmp/pytest-XXX/logs
        workspace_root_for_patch = temp_log_dir.parent

        # Create a sensitive file *outside* the legitimate log directory
        sensitive_file_path = workspace_root_for_patch / "sensitive_file.txt"
        sensitive_file_path.write_text("secret data")

        # Attempt to access it using .. in log_file_name
        # This value would normally be caught by Pydantic if LogViewInput.log_file_name was strictly enforced
        # as Literal["api.log", ...] *before* this plugin.run(). For this test, we directly set context.
        context['log_file_name'] = "../sensitive_file.txt" 
        context['tail_lines'] = "5"

        with patch('pathlib.Path.cwd', return_value=workspace_root_for_patch):
            with pytest.raises(PluginExecutionError, match="Security risk: Attempt to access file outside of designated log directory"):
                # Inside plugin.run():
                # self.typed_cfg.log_directory = "logs" (from plugin_config)
                # workspace_root = workspace_root_for_patch
                # base_log_dir = (workspace_root_for_patch / "logs").resolve() == temp_log_dir.resolve()
                # log_file_name = "../sensitive_file.txt"
                # raw_target_file_path = temp_log_dir / "../sensitive_file.txt"
                # target_file_path = (temp_log_dir / "../sensitive_file.txt").resolve() = workspace_root_for_patch / "sensitive_file.txt"
                # Security check: (workspace_root_for_patch / "sensitive_file.txt").startswith(temp_log_dir) -> False. This should raise.
                await plugin.run(context)
    
    async def test_input_model_not_defined(self, plugin_config: LogViewConfig, context: PipelineContext, temp_log_dir: Path):
        class NoInputPlugin(LogViewPlugin):
            InputModel = None
        
        plugin = NoInputPlugin(config=plugin_config.model_dump())
        with pytest.raises(PluginExecutionError, match="log_view plugin InputModel not defined."):
            with patch('pathlib.Path.cwd', return_value=temp_log_dir.parent):
                await plugin.run(context)

    async def test_output_model_not_defined(self, temp_log_dir: Path, plugin_config: LogViewConfig, context: PipelineContext):
        class NoOutputPlugin(LogViewPlugin):
            OutputModel = None

        plugin = NoOutputPlugin(config=plugin_config.model_dump())
        log_file = temp_log_dir / "output_test.log"
        log_file.write_text("line1\nline2")
        context['log_file_name'] = "output_test.log"
        context['tail_lines'] = "1"
        
        with pytest.raises(PluginExecutionError, match="log_view plugin OutputModel not defined."):
            with patch('pathlib.Path.cwd', return_value=temp_log_dir.parent):
                await plugin.run(context)

    async def test_permission_error_reading_file(self, temp_log_dir: Path, plugin_config: LogViewConfig, context: PipelineContext):
        plugin = LogViewPlugin(config=plugin_config.model_dump())
        log_file = temp_log_dir / "restricted.log"
        log_file.write_text("content")
        
        context['log_file_name'] = "restricted.log"
        context['tail_lines'] = "5"

        with patch('pathlib.Path.cwd', return_value=temp_log_dir.parent):
            # Mock open to raise PermissionError
            with patch('builtins.open', side_effect=PermissionError("Test permission denied")):
                with pytest.raises(PluginExecutionError, match="Permission denied for log file"):
                    await plugin.run(context) 