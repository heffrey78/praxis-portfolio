from unittest.mock import MagicMock

import pytest
from typer.testing import CliRunner

from src.cli.plugin import app

runner = CliRunner()


@pytest.fixture()
def mock_executor(monkeypatch):
    executor = MagicMock()
    executor.plugins = {"mock_plugin": MagicMock()}

    async def mock_execute(*args, **kwargs):
        return {"ok": True}

    executor.execute_plugin.side_effect = mock_execute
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
