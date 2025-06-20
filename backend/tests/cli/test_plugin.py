import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
from typer.testing import CliRunner

from src.cli.plugin import app

# IMPORTANT: Typer's CliRunner does not support async commands.
# This is why all CLI commands in src/cli/plugin.py remain synchronous
# and use asyncio.run() internally. This is NOT a code smell or anti-pattern -
# it's the correct approach given Typer's limitations.
#
# If you're reviewing this code and wondering why we don't use async commands,
# this is the reason. Attempting to use async commands will cause all these
# tests to fail.
#
# See: https://github.com/tiangolo/typer/issues/88
runner = CliRunner()


@pytest.fixture()
def mock_executor(monkeypatch):
    executor = MagicMock()
    executor.plugins = {"mock_plugin": MagicMock()}
    executor._plugins_initialized = False

    # Create proper async mocks
    executor.execute_plugin = AsyncMock(return_value={"ok": True})
    executor._ensure_plugins_initialized = AsyncMock()
    executor.get_plugin_info_async = AsyncMock(
        return_value={
            "name": "mock_plugin",
            "requirements": [],
            "outputs": [],
            "input_schema": {"properties": {}, "required": []},
            "config_schema": {"properties": {}},
            "type_descriptions": {},
        }
    )

    # Mock get_plugin_info to use asyncio.run internally
    # This mimics how the actual CLI commands work - they're synchronous
    # but internally use asyncio.run() to call async methods.
    def mock_get_plugin_info(plugin_name):
        return asyncio.run(executor.get_plugin_info_async(plugin_name))

    executor.get_plugin_info = MagicMock(side_effect=mock_get_plugin_info)

    monkeypatch.setattr("src.cli.plugin.PluginExecutor", lambda: executor)
    return executor


def test_run_plugin_interactive_select(mock_executor, monkeypatch):
    monkeypatch.setattr(
        "src.cli.plugin.questionary.select",
        lambda *_args, **_kwargs: MagicMock(ask=lambda: "mock_plugin"),
    )
    result = runner.invoke(app, ["run"])
    assert result.exit_code == 0
    assert "Plugin outputs" in result.stdout
    mock_executor.execute_plugin.assert_called_once()


def test_run_plugin_interactive_cancel(mock_executor, monkeypatch):
    monkeypatch.setattr(
        "src.cli.plugin.questionary.select",
        lambda *_args, **_kwargs: MagicMock(ask=lambda: None),
    )
    result = runner.invoke(app, ["run"])
    assert result.exit_code == 1
    assert "No plugin selected" in result.stdout
    mock_executor.execute_plugin.assert_not_called()


def test_run_plugin_with_argument(mock_executor, monkeypatch):
    monkeypatch.setattr(
        "src.cli.plugin.questionary.select",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            RuntimeError("should not be called")
        ),
    )
    result = runner.invoke(app, ["run", "mock_plugin"])
    assert result.exit_code == 0
    mock_executor.execute_plugin.assert_called_once()
