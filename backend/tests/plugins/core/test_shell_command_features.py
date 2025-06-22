"""Tests for shell command plugin advanced features."""

import os
import platform
from unittest.mock import AsyncMock, Mock, patch

import pytest

from src.core.context import PipelineContext
from src.plugins.core.shell_command.models import ShellCommandConfig
from src.plugins.core.shell_command.plugin import ShellCommandPlugin
from src.plugins.core.shell_command.shell_detector import (
    detect_shell,
    get_shell_command,
)


class TestShellDetection:
    """Test shell detection functionality."""

    @pytest.mark.unit()
    def test_detect_shell_windows(self) -> None:
        """Test shell detection on Windows."""
        with (
            patch("platform.system", return_value="Windows"),
            patch("shutil.which") as mock_which,
        ):
            # Test PowerShell Core available
            mock_which.side_effect = lambda cmd: cmd == "pwsh"
            assert detect_shell() == "pwsh"

            # Test Windows PowerShell available
            mock_which.side_effect = lambda cmd: cmd == "powershell"
            assert detect_shell() == "powershell"

            # Test fallback to cmd
            mock_which.side_effect = lambda cmd: False
            assert detect_shell() == "cmd"

    @pytest.mark.unit()
    def test_detect_shell_unix(self) -> None:
        """Test shell detection on Unix-like systems."""
        with patch("platform.system", return_value="Linux"):
            with (
                patch("os.environ", {"SHELL": "/bin/zsh"}),
                patch("shutil.which") as mock_which,
            ):
                # Test user's shell is available
                mock_which.side_effect = lambda cmd: cmd == "zsh"
                assert detect_shell() == "zsh"

            # Test fallback to bash
            with patch("os.environ", {}), patch("shutil.which") as mock_which:
                mock_which.side_effect = lambda cmd: cmd == "bash"
                assert detect_shell() == "bash"

    @pytest.mark.unit()
    def test_get_shell_command(self) -> None:
        """Test shell command construction."""
        # PowerShell
        cmd_parts = get_shell_command("powershell", "Get-Process", [])
        assert cmd_parts == [
            "powershell",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "Get-Process",
        ]

        # PowerShell with custom args
        cmd_parts = get_shell_command(
            "pwsh", "Get-Process", ["-ExecutionPolicy", "Bypass"]
        )
        assert cmd_parts == ["pwsh", "-ExecutionPolicy", "Bypass", "Get-Process"]

        # CMD
        cmd_parts = get_shell_command("cmd", "dir", [])
        assert cmd_parts == ["cmd", "/c", "dir"]

        # Bash
        cmd_parts = get_shell_command("bash", "ls -la", [])
        assert cmd_parts == ["bash", "-c", "ls -la"]

        # Bash with custom args
        cmd_parts = get_shell_command("bash", "ls -la", ["-x"])
        assert cmd_parts == ["bash", "-x", "ls -la"]


class TestShellCommandAdvancedFeatures:
    """Test advanced features of shell command plugin."""

    @pytest.fixture()
    def mock_artifact_manager(self) -> Mock:
        """Create a mock artifact manager."""
        return Mock()

    def create_plugin(
        self, mock_artifact_manager: Mock, config: dict
    ) -> ShellCommandPlugin:
        """Create plugin instance with specific config."""
        return ShellCommandPlugin(artifact_manager=mock_artifact_manager, config=config)

    @pytest.fixture()
    def context(self, mock_artifact_manager: Mock) -> PipelineContext:
        """Create pipeline context."""
        return PipelineContext(
            task_id="test-task-123", artifact_manager=mock_artifact_manager
        )

    @pytest.mark.unit()
    async def test_shell_mode_validation(self) -> None:
        """Test shell mode configuration validation."""
        # Valid shell
        config = ShellCommandConfig(command="echo test", shell_mode=True, shell="bash")
        assert config.shell == "bash"

        # Invalid shell
        with pytest.raises(ValueError, match="Invalid shell"):
            ShellCommandConfig(
                command="echo test", shell_mode=True, shell="invalid_shell"
            )

        # Interactive mode field doesn't exist yet (commented out in models)
        # When it's added, it should validate appropriately

    @pytest.mark.unit()
    @patch("asyncio.create_subprocess_exec")
    async def test_shell_mode_execution(
        self,
        mock_subprocess: AsyncMock,
        mock_artifact_manager: Mock,
        context: PipelineContext,
    ) -> None:
        """Test command execution in shell mode."""
        # Mock process
        mock_process = AsyncMock()
        mock_process.communicate.return_value = (b"Hello from shell\n", b"")
        mock_process.returncode = 0
        mock_subprocess.return_value = mock_process

        # Create plugin with shell mode config
        plugin = self.create_plugin(
            mock_artifact_manager,
            {
                "command": "echo 'Hello' | tr '[:lower:]' '[:upper:]'",
                "shell_mode": True,
                "shell": "bash",
            },
        )

        # Execute
        output = await plugin.run(context)

        # Verify shell command construction
        mock_subprocess.assert_called_once()
        args = mock_subprocess.call_args[0]
        assert args[0] == "bash"
        assert args[1] == "-c"
        assert args[2] == "echo 'Hello' | tr '[:lower:]' '[:upper:]'"

        # Verify output
        assert output.stdout == "Hello from shell\n"
        assert output.exit_code == 0
        assert output.shell_used == "bash"
        assert not output.was_streamed

    @pytest.mark.unit()
    async def test_shell_mode_dangerous_commands(
        self, mock_artifact_manager: Mock, context: PipelineContext
    ) -> None:
        """Test dangerous command blocking in shell mode."""
        # PowerShell dangerous command
        plugin = self.create_plugin(
            mock_artifact_manager,
            {
                "command": "Invoke-Expression 'malicious code'",
                "shell_mode": True,
                "shell": "powershell",
            },
        )

        with pytest.raises(ValueError, match="PowerShell command blocked"):
            await plugin.run(context)

        # CMD dangerous command
        plugin = self.create_plugin(
            mock_artifact_manager,
            {"command": "del /s /q C:\\*", "shell_mode": True, "shell": "cmd"},
        )

        with pytest.raises(ValueError, match="CMD command blocked"):
            await plugin.run(context)

    @pytest.mark.unit()
    @patch("asyncio.create_subprocess_exec")
    async def test_streaming_output(
        self,
        mock_subprocess: AsyncMock,
        mock_artifact_manager: Mock,
        context: PipelineContext,
    ) -> None:
        """Test streaming output mode."""
        # Mock process with streaming
        mock_process = AsyncMock()
        mock_process.returncode = None  # Process still running

        # Mock stdout stream
        mock_stdout = AsyncMock()
        chunks = [b"Line 1\n", b"Line 2\n", b"Line 3\n", b""]
        mock_stdout.read.side_effect = chunks
        mock_process.stdout = mock_stdout

        # Mock stderr stream
        mock_stderr = AsyncMock()
        mock_stderr.read.side_effect = [b""]
        mock_process.stderr = mock_stderr

        # Mock process completion
        async def wait_and_complete():
            mock_process.returncode = 0

        mock_process.wait.side_effect = wait_and_complete
        mock_subprocess.return_value = mock_process

        # Create plugin with streaming config
        plugin = self.create_plugin(
            mock_artifact_manager,
            {"command": "echo test", "stream_output": True, "buffer_size": 1024},
        )

        # Execute
        output = await plugin.run(context)

        # Verify output was streamed
        assert output.stdout == "Line 1\nLine 2\nLine 3\n"
        assert output.was_streamed
        assert output.exit_code == 0

        # Verify stream reading
        assert mock_stdout.read.call_count >= 3

    @pytest.mark.unit()
    async def test_shell_mode_with_pipes(
        self, mock_artifact_manager: Mock, context: PipelineContext
    ) -> None:
        """Test shell mode with pipe operations."""
        # Skip on Windows CI
        if platform.system() == "Windows" and os.environ.get("CI"):
            pytest.skip("Shell pipe tests unreliable on Windows CI")

        plugin = self.create_plugin(
            mock_artifact_manager,
            {
                "command": "echo 'hello world' | wc -w",
                "shell_mode": True,
                "shell": "bash" if platform.system() != "Windows" else "cmd",
            },
        )

        output = await plugin.run(context)

        # Output should be "2" (two words)
        assert output.stdout.strip() in ["2", "       2"]  # Some systems pad the output
        assert output.exit_code == 0
        assert output.shell_used in ["bash", "cmd"]

    @pytest.mark.unit()
    async def test_shell_mode_auto_detection(
        self, mock_artifact_manager: Mock, context: PipelineContext
    ) -> None:
        """Test automatic shell detection."""
        plugin = self.create_plugin(
            mock_artifact_manager,
            {
                "command": "echo test",
                "shell_mode": True,
                # No shell specified - should auto-detect
            },
        )

        output = await plugin.run(context)

        assert output.stdout.strip() == "test"
        assert output.exit_code == 0
        assert output.shell_used is not None  # Shell was auto-detected

    @pytest.mark.unit()
    async def test_simple_command_with_defaults(
        self, mock_artifact_manager: Mock, context: PipelineContext
    ) -> None:
        """Test simple commands work with default configuration."""
        # Simple command with defaults
        plugin = self.create_plugin(mock_artifact_manager, {"command": "echo hello"})

        output = await plugin.run(context)

        assert output.stdout.strip() == "hello"
        assert output.exit_code == 0
        assert output.shell_used is not None  # Shell mode is true by default
        assert not output.was_streamed

    @pytest.mark.integration()
    async def test_streaming_timeout(
        self, mock_artifact_manager: Mock, context: PipelineContext
    ) -> None:
        """Test streaming with command timeout."""
        plugin = self.create_plugin(
            mock_artifact_manager,
            {"command": "sleep 5", "stream_output": True, "timeout": 1},
        )

        with pytest.raises(RuntimeError, match="timed out"):
            await plugin.run(context)
