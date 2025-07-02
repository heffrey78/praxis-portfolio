"""Integration tests for shell command plugin."""

import json
import sys
from pathlib import Path
from typing import Any

import pytest

from src.core.context import PipelineContext
from src.core.dependency_container import DependencyContainer
from src.plugins.core.shell_command.models import ShellCommandConfig
from src.plugins.core.shell_command.plugin import ShellCommandPlugin


@pytest.fixture()
def container() -> DependencyContainer:
    """Create a dependency container for integration tests."""
    return DependencyContainer()


@pytest.fixture()
async def context(container: DependencyContainer) -> PipelineContext:
    """Create a pipeline context."""
    return PipelineContext(
        task_id="integration-test", artifact_manager=container.get_artifact_manager()
    )


@pytest.mark.integration()
class TestShellCommandIntegration:
    """Integration tests for shell command plugin."""

    @pytest.mark.asyncio()
    async def test_plugin_discovery(self, container: DependencyContainer) -> None:
        """Test that shell command plugin is discoverable."""
        # Act
        step_registry = container.get_step_registry()
        plugin = step_registry.get_plugin("shell_command")

        # Assert
        assert isinstance(plugin, ShellCommandPlugin)

    @pytest.mark.asyncio()
    async def test_chaining_with_json_output(
        self, container: DependencyContainer, context: PipelineContext, tmp_path: Path
    ) -> None:
        """Test shell command output can be used by downstream plugins."""
        # Arrange
        test_data = {
            "items": ["item1", "item2", "item3"],
            "count": 3,
            "status": "success",
        }

        # Create a JSON file
        json_file = tmp_path / "test.json"
        json_file.write_text(json.dumps(test_data))

        # Configure shell command to read JSON
        if sys.platform == "win32":
            command = f'type "{json_file}"'
        else:
            command = f'cat "{json_file}"'

        config = ShellCommandConfig(command=command, parse_mode="json")

        # Create and configure plugin
        step_registry = container.get_step_registry()
        plugin = step_registry.get_plugin("shell_command")
        plugin.config = config

        # Act
        result = await plugin.run(context)

        # Assert
        assert result.parsed_data == test_data
        assert result.exit_code == 0

        # Verify data is accessible via context
        context["shell_output"] = result
        assert context["shell_output"].parsed_data["count"] == 3

    @pytest.mark.asyncio()
    async def test_concurrent_execution(self, container: DependencyContainer) -> None:
        """Test multiple shell commands can run concurrently."""
        # Arrange
        configs = [
            ShellCommandConfig(command="echo 'Task 1'"),
            ShellCommandConfig(command="echo 'Task 2'"),
            ShellCommandConfig(command="echo 'Task 3'"),
        ]

        async def run_command(config: ShellCommandConfig, task_id: str) -> Any:
            step_registry = container.get_step_registry()
            plugin = step_registry.get_plugin("shell_command")
            plugin.config = config
            ctx = PipelineContext(
                task_id=task_id, artifact_manager=container.get_artifact_manager()
            )
            return await plugin.run(ctx)

        # Act
        import asyncio

        results = await asyncio.gather(
            run_command(configs[0], "task-1"),
            run_command(configs[1], "task-2"),
            run_command(configs[2], "task-3"),
        )

        # Assert
        assert len(results) == 3
        assert all(r.exit_code == 0 for r in results)
        assert results[0].stdout.strip() == "Task 1"
        assert results[1].stdout.strip() == "Task 2"
        assert results[2].stdout.strip() == "Task 3"

    @pytest.mark.asyncio()
    async def test_artifact_creation(
        self, container: DependencyContainer, context: PipelineContext, tmp_path: Path
    ) -> None:
        """Test shell command can create artifacts."""
        # Arrange
        output_file = tmp_path / "output.txt"
        content = "This is test content"

        if sys.platform == "win32":
            command = f'echo {content} > "{output_file}"'
        else:
            command = f'echo "{content}" > "{output_file}"'

        config = ShellCommandConfig(command=command, working_dir=str(tmp_path))

        step_registry = container.get_step_registry()
        plugin = step_registry.get_plugin("shell_command")
        plugin.config = config

        # Act
        result = await plugin.run(context)

        # Assert
        assert result.exit_code == 0
        assert output_file.exists()
        assert content in output_file.read_text()

    @pytest.mark.asyncio()
    async def test_error_propagation(
        self, container: DependencyContainer, context: PipelineContext
    ) -> None:
        """Test that errors are properly propagated."""
        # Arrange
        config = ShellCommandConfig(
            command="exit 42" if sys.platform != "win32" else "cmd /c exit 42"
        )

        step_registry = container.get_step_registry()
        plugin = step_registry.get_plugin("shell_command")
        plugin.config = config

        # Act & Assert
        with pytest.raises(RuntimeError) as exc_info:
            await plugin.run(context)

        assert "exit code 42" in str(exc_info.value)

    @pytest.mark.asyncio()
    async def test_pipeline_like_execution(
        self,
        container: DependencyContainer,
        tmp_path: Path,
    ) -> None:
        """Test shell commands in a pipeline-like sequence."""
        # This simulates how the plugin would work in an actual pipeline

        # Step 1: Create a file
        ctx1 = PipelineContext("step-1", container.get_artifact_manager())
        step_registry = container.get_step_registry()
        plugin1 = step_registry.get_plugin("shell_command")

        test_file = tmp_path / "data.txt"
        plugin1.config = ShellCommandConfig(
            command=f'echo "Line 1\nLine 2\nLine 3" > "{test_file}"'
            if sys.platform != "win32"
            else f'echo Line 1 > "{test_file}" && echo Line 2 >> "{test_file}" && echo Line 3 >> "{test_file}"',
            working_dir=str(tmp_path),
        )
        result1 = await plugin1.run(ctx1)
        assert result1.exit_code == 0

        # Step 2: Count lines
        ctx2 = PipelineContext("step-2", container.get_artifact_manager())
        plugin2 = step_registry.get_plugin("shell_command")

        if sys.platform == "win32":
            plugin2.config = ShellCommandConfig(
                command=f'find /c /v "" "{test_file}"', working_dir=str(tmp_path)
            )
        else:
            plugin2.config = ShellCommandConfig(
                command=f'wc -l "{test_file}"', working_dir=str(tmp_path)
            )

        result2 = await plugin2.run(ctx2)
        assert result2.exit_code == 0
        assert "3" in result2.stdout  # Should contain line count

        # Step 3: Search for pattern
        ctx3 = PipelineContext("step-3", container.get_artifact_manager())
        plugin3 = step_registry.get_plugin("shell_command")

        if sys.platform == "win32":
            plugin3.config = ShellCommandConfig(
                command=f'findstr "Line 2" "{test_file}"',
                working_dir=str(tmp_path),
                success_exit_codes=[0, 1],  # findstr returns 1 if no match
            )
        else:
            plugin3.config = ShellCommandConfig(
                command=f'grep "Line 2" "{test_file}"',
                working_dir=str(tmp_path),
                success_exit_codes=[0, 1],  # grep returns 1 if no match
            )

        result3 = await plugin3.run(ctx3)
        assert "Line 2" in result3.stdout
