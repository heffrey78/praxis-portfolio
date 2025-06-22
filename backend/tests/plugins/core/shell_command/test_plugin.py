"""Unit tests for shell command plugin."""

import json
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from src.core.context import PipelineContext
from src.core.plugin_types import PluginType
from src.plugins.core.shell_command.models import (
    ShellCommandConfig,
    ShellCommandInput,
    ShellCommandOutput,
)
from src.plugins.core.shell_command.plugin import ShellCommandPlugin


@pytest.fixture()
def mock_artifact_manager() -> Mock:
    """Create a mock artifact manager."""
    return Mock()


@pytest.fixture()
def mock_context(mock_artifact_manager: Mock) -> PipelineContext:
    """Create a mock pipeline context."""
    context = PipelineContext(
        task_id="test-task", artifact_manager=mock_artifact_manager
    )
    return context


@pytest.fixture()
def plugin(mock_artifact_manager: Mock) -> ShellCommandPlugin:
    """Create a shell command plugin instance."""
    # Plugin needs a valid config to initialize
    config = {"command": "echo test"}
    return ShellCommandPlugin(artifact_manager=mock_artifact_manager, config=config)


class TestShellCommandPlugin:
    """Test suite for ShellCommandPlugin."""

    def test_plugin_attributes(self, plugin: ShellCommandPlugin) -> None:
        """Test plugin has correct attributes."""
        assert plugin.plugin_type == PluginType.DEFAULT
        assert plugin.InputModel == ShellCommandInput
        assert plugin.OutputModel == ShellCommandOutput
        assert plugin.ConfigModel == ShellCommandConfig

    @pytest.mark.asyncio()
    async def test_simple_echo_command(
        self, plugin: ShellCommandPlugin, mock_context: PipelineContext
    ) -> None:
        """Test executing a simple echo command."""
        # Arrange
        config = ShellCommandConfig(command="echo 'Hello, World!'")
        plugin.config = config

        # Act
        result = await plugin.run(mock_context)

        # Assert
        assert isinstance(result, ShellCommandOutput)
        assert result.stdout.strip() == "Hello, World!"
        assert result.stderr == ""
        assert result.exit_code == 0
        assert result.command_executed == "echo 'Hello, World!'"
        assert result.execution_time > 0

    @pytest.mark.asyncio()
    async def test_command_with_json_output(
        self, plugin: ShellCommandPlugin, mock_context: PipelineContext
    ) -> None:
        """Test parsing JSON output from command."""
        # Arrange
        json_data = {"status": "ok", "value": 42}
        config = ShellCommandConfig(
            command=f"echo '{json.dumps(json_data)}'", parse_mode="json"
        )
        plugin.config = config

        # Act
        result = await plugin.run(mock_context)

        # Assert
        assert result.parsed_data == json_data
        assert result.data == json_data  # Test alias

    @pytest.mark.asyncio()
    async def test_command_with_invalid_json(
        self, plugin: ShellCommandPlugin, mock_context: PipelineContext
    ) -> None:
        """Test handling invalid JSON output."""
        # Arrange
        config = ShellCommandConfig(command="echo 'not valid json'", parse_mode="json")
        plugin.config = config

        # Act
        result = await plugin.run(mock_context)

        # Assert
        assert result.parsed_data is None
        assert result.stdout.strip() == "not valid json"

    @pytest.mark.asyncio()
    async def test_command_with_non_zero_exit_code(
        self, plugin: ShellCommandPlugin, mock_context: PipelineContext
    ) -> None:
        """Test command that returns non-zero exit code."""
        # Arrange
        config = ShellCommandConfig(
            command="grep nonexistent /dev/null"  # Will return exit code 1
        )
        plugin.config = config

        # Act & Assert
        with pytest.raises(RuntimeError) as exc_info:
            await plugin.run(mock_context)

        assert "exit code 1" in str(exc_info.value)

    @pytest.mark.asyncio()
    async def test_command_with_allowed_exit_codes(
        self, plugin: ShellCommandPlugin, mock_context: PipelineContext
    ) -> None:
        """Test command with non-zero exit code that's allowed."""
        # Arrange
        config = ShellCommandConfig(
            command="grep nonexistent /dev/null", success_exit_codes=[0, 1]
        )
        plugin.config = config

        # Act
        result = await plugin.run(mock_context)

        # Assert
        assert result.exit_code == 1
        assert isinstance(result, ShellCommandOutput)

    @pytest.mark.asyncio()
    async def test_command_timeout(
        self, plugin: ShellCommandPlugin, mock_context: PipelineContext
    ) -> None:
        """Test command timeout handling."""
        # Arrange
        config = ShellCommandConfig(
            command="sleep 10",
            timeout=1,  # 1 second timeout
        )
        plugin.config = config

        # Act & Assert
        with pytest.raises(RuntimeError) as exc_info:
            await plugin.run(mock_context)

        assert "timed out" in str(exc_info.value)

    @pytest.mark.asyncio()
    async def test_working_directory(
        self, plugin: ShellCommandPlugin, mock_context: PipelineContext, tmp_path: Path
    ) -> None:
        """Test command execution in specific working directory."""
        # Arrange
        test_file = tmp_path / "test.txt"
        test_file.write_text("test content")

        config = ShellCommandConfig(
            command="pwd" if sys.platform != "win32" else "cd",
            working_dir=str(tmp_path),
        )
        plugin.config = config

        # Act
        result = await plugin.run(mock_context)

        # Assert
        assert str(tmp_path) in result.stdout

    @pytest.mark.asyncio()
    async def test_invalid_working_directory(
        self, plugin: ShellCommandPlugin, mock_context: PipelineContext
    ) -> None:
        """Test error when working directory doesn't exist."""
        # Arrange
        config = ShellCommandConfig(
            command="echo test", working_dir="/nonexistent/directory"
        )
        plugin.config = config

        # Act & Assert
        with pytest.raises(ValueError, match="does not exist") as exc_info:
            await plugin.run(mock_context)

    @pytest.mark.asyncio()
    async def test_environment_variables(
        self, plugin: ShellCommandPlugin, mock_context: PipelineContext
    ) -> None:
        """Test passing environment variables to command."""
        # Arrange
        # Use sh/bash to expand environment variables
        if sys.platform != "win32":
            config = ShellCommandConfig(
                command="sh -c 'echo $TEST_VAR'", env={"TEST_VAR": "test_value"}
            )
        else:
            config = ShellCommandConfig(
                command="cmd /c echo %TEST_VAR%", env={"TEST_VAR": "test_value"}
            )
        plugin.config = config

        # Act
        result = await plugin.run(mock_context)

        # Assert
        assert "test_value" in result.stdout

    @pytest.mark.asyncio()
    async def test_large_output_truncation(
        self, plugin: ShellCommandPlugin, mock_context: PipelineContext
    ) -> None:
        """Test that large output is truncated."""
        # Arrange
        # Generate large output using yes command or similar
        if sys.platform == "win32":
            # Windows: use for loop to generate output
            config = ShellCommandConfig(
                command='cmd /c "for /l %i in (1,1,1000000) do @echo This is a line of text that will be repeated many times"',
                timeout=5,  # Limit execution time
            )
        else:
            # Unix: use seq to generate numbered lines
            config = ShellCommandConfig(
                command="seq 1 100000",
                timeout=5,  # Limit execution time
            )
        plugin.config = config

        # Act
        result = await plugin.run(mock_context)

        # Assert
        # Should have generated significant output
        assert len(result.stdout) > 1000  # At least some output
        # If output exceeds max size, it should be truncated
        if len(result.stdout) >= plugin.max_output_size:
            assert "[output truncated]" in result.stdout

    @pytest.mark.asyncio()
    async def test_stderr_capture(
        self, plugin: ShellCommandPlugin, mock_context: PipelineContext
    ) -> None:
        """Test capturing stderr output."""
        # Arrange
        if sys.platform == "win32":
            # Windows: echo to stderr using >&2
            config = ShellCommandConfig(
                command='cmd /c "echo error message >&2"', capture_stderr=True
            )
        else:
            # Unix: use bash -c to echo to stderr
            config = ShellCommandConfig(
                command="bash -c 'echo error message >&2'", capture_stderr=True
            )
        plugin.config = config

        # Act
        result = await plugin.run(mock_context)

        # Assert
        assert "error message" in result.stderr

    @pytest.mark.asyncio()
    async def test_health_check(self, plugin: ShellCommandPlugin) -> None:
        """Test plugin health check."""
        # Act
        is_healthy = await plugin.health_check()

        # Assert
        assert is_healthy is True

    def test_output_aliases(self) -> None:
        """Test ShellCommandOutput property aliases."""
        # Arrange
        output = ShellCommandOutput(
            stdout="test output",
            stderr="",
            exit_code=0,
            parsed_data={"key": "value"},
            command_executed="echo test",
            execution_time=0.1,
        )

        # Assert
        assert output.text == output.stdout
        assert output.data == output.parsed_data


class TestShellCommandConfig:
    """Test suite for ShellCommandConfig validation."""

    def test_dangerous_command_validation(self) -> None:
        """Test that dangerous commands are blocked."""
        dangerous_commands = [
            "rm -rf /",
            "rm -rf /*",
            "format c:",
            "dd if=/dev/zero of=/dev/sda",
            "mkfs.ext4 /dev/sda",
            ":(){ :|:& };:",  # Fork bomb
        ]

        for cmd in dangerous_commands:
            with pytest.raises(ValidationError, match="Command blocked"):
                ShellCommandConfig(command=cmd)

    def test_safe_commands_allowed(self) -> None:
        """Test that safe commands are allowed."""
        safe_commands = [
            "echo hello",
            "ls -la",
            "grep pattern file.txt",
            "rm file.txt",  # Specific file removal is OK
            "kubectl get pods",
            "docker ps",
        ]

        for cmd in safe_commands:
            config = ShellCommandConfig(command=cmd)
            assert config.command == cmd

    def test_working_dir_validation(self) -> None:
        """Test working directory validation."""
        # Test that .. is now allowed (we've changed this for flexibility)
        config = ShellCommandConfig(command="echo test", working_dir="../parent")
        assert config.working_dir == "../parent"

        # Test that absolute paths are OK
        config = ShellCommandConfig(command="echo test", working_dir="/tmp")
        assert config.working_dir == "/tmp"

        # Test that relative paths are OK
        config = ShellCommandConfig(command="echo test", working_dir="./subdir")
        assert config.working_dir == "./subdir"

    def test_timeout_validation(self) -> None:
        """Test timeout value validation."""
        # Test minimum
        with pytest.raises(ValidationError):
            ShellCommandConfig(command="echo test", timeout=0)

        # Test maximum
        with pytest.raises(ValidationError):
            ShellCommandConfig(command="echo test", timeout=3601)

        # Test valid range
        config = ShellCommandConfig(command="echo test", timeout=300)
        assert config.timeout == 300


class TestShellCommandInput:
    """Test suite for ShellCommandInput."""

    def test_accepts_any_fields(self) -> None:
        """Test that input model accepts any fields."""
        # Arrange & Act
        # Using model_validate to test extra fields support
        data = {"foo": "bar", "number": 42, "nested": {"key": "value"}}
        input_model = ShellCommandInput.model_validate(data)

        # Assert - extra fields should be accessible via dict access
        model_data = input_model.model_dump()
        assert model_data.get("foo") == "bar"
        assert model_data.get("number") == 42
        assert model_data.get("nested") == {"key": "value"}

    def test_schema_metadata(self) -> None:
        """Test input model schema metadata."""
        schema = ShellCommandInput.model_json_schema()
        extra = schema.get("input_types", [])

        # Should accept any input type
        assert "*" in extra or "input_types" not in schema
