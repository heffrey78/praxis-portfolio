"""Tests for `praxis plugin run` CLI command."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from src.cli.plugin import app


@pytest.fixture()
def runner() -> CliRunner:  # type: ignore[name-defined]
    """Return a Typer CLI runner instance."""
    return CliRunner()


def test_plugin_run_echo_success(runner: CliRunner, tmp_path: Path) -> None:  # type: ignore[name-defined]
    """Run the built-in *echo* plugin and verify it exits successfully.

    This exercises the entire CLI → PluginExecutor → plugin path and ensures
    that a minimal plugin can be executed and artifacts are written.
    """
    artifacts_dir = tmp_path / "artifacts"

    result = runner.invoke(
        app,
        [
            "run",
            "echo",
            "-c",
            json.dumps({"echo_value": "hello"}),
            "-a",
            str(artifacts_dir),
        ],
    )

    # Command should succeed.
    assert result.exit_code == 0, result.output

    # Output JSON (rich print_json) should contain our echoed value.
    assert "echoed_value" in result.output
    assert "hello" in result.output

    # An artifact directory should have been created; echo saves into task subdir.
    assert artifacts_dir.exists()
    echo_artifact = artifacts_dir / "plugin_run" / "echo_output.txt"
    assert echo_artifact.exists()


def test_plugin_run_not_found(runner: CliRunner) -> None:  # type: ignore[name-defined]
    """Running a nonexistent plugin should fail with exit code 1."""
    result = runner.invoke(app, ["run", "nonexistent_plugin"])

    assert result.exit_code == 1
    assert "Plugin 'nonexistent_plugin' not found" in result.output
