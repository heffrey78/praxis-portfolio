"""Tests for PluginExecutor async behavior and event loop management.

IMPORTANT: These tests verify that PluginExecutor works correctly in both
CLI and server (FastAPI) contexts. The key requirement is that PluginExecutor
must NEVER create or manage event loops - it should work within whatever
event loop context it's called from.

See docs/event-loop-management-guide.md for detailed explanation of the
event loop management patterns used in this codebase.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import BaseModel

from src.core.context import PipelineContext
from src.core.plugin_executor import PluginExecutor
from src.plugins.plugin_base import PluginBase


class MockInputModel(BaseModel):
    """Mock input model."""

    input: str


class MockOutputModel(BaseModel):
    """Mock output model."""

    output: str


class MockPlugin(PluginBase):
    """Mock plugin for testing."""

    requirements = ["input"]
    outputs = ["output"]

    InputModel = MockInputModel
    OutputModel = MockOutputModel

    async def run(self, context: PipelineContext) -> MockOutputModel:
        input_value = context.get("input", "default")
        return MockOutputModel(output=f"processed: {input_value}")


@pytest.mark.asyncio()
async def test_execute_plugin_async_context():
    """Test that execute_plugin works correctly in async context."""
    # Create executor with mocked plugin discovery
    executor = PluginExecutor(use_plugin_manager=False)
    executor.plugins = {"mock_plugin": MockPlugin}
    executor._plugins_initialized = True

    # Execute plugin
    result = await executor.execute_plugin(
        "mock_plugin", {"input": "test_value"}, "/tmp/test_artifacts"
    )

    assert result == {"output": "processed: test_value"}


@pytest.mark.asyncio()
async def test_plugin_initialization_deferred():
    """Test that plugin initialization is deferred until first use."""
    executor = PluginExecutor(use_plugin_manager=True)

    # Plugins should not be initialized yet
    assert not executor._plugins_initialized
    assert len(executor.plugins) == 0

    # Mock the plugin manager
    mock_plugin_manager = AsyncMock()
    mock_plugin_manager.initialize = AsyncMock()
    mock_plugin_manager.get_all_plugins = MagicMock(return_value={"test": MockPlugin})
    executor.plugin_manager = mock_plugin_manager

    # Call _ensure_plugins_initialized
    await executor._ensure_plugins_initialized()

    # Should be initialized now
    assert executor._plugins_initialized
    assert "test" in executor.plugins
    mock_plugin_manager.initialize.assert_called_once()


@pytest.mark.asyncio()
async def test_multiple_concurrent_plugin_executions():
    """Test that multiple plugins can be executed concurrently."""
    executor = PluginExecutor(use_plugin_manager=False)
    executor.plugins = {
        "plugin1": MockPlugin,
        "plugin2": MockPlugin,
        "plugin3": MockPlugin,
    }
    executor._plugins_initialized = True

    # Execute multiple plugins concurrently
    tasks = [
        executor.execute_plugin(
            f"plugin{i}", {"input": f"value{i}"}, f"/tmp/artifacts{i}"
        )
        for i in range(1, 4)
    ]

    results = await asyncio.gather(*tasks)

    assert len(results) == 3
    assert results[0] == {"output": "processed: value1"}
    assert results[1] == {"output": "processed: value2"}
    assert results[2] == {"output": "processed: value3"}


def test_no_event_loop_creation():
    """Test that PluginExecutor doesn't create event loops."""
    # This test should run without an active event loop
    # Ensure we're not in an async context
    try:
        asyncio.get_running_loop()
        pytest.skip("Test requires no active event loop")
    except RuntimeError:
        pass

    # Creating executor should not create an event loop
    executor = PluginExecutor(use_plugin_manager=True)

    # Still no event loop
    with pytest.raises(RuntimeError):
        asyncio.get_running_loop()


@pytest.mark.asyncio()
async def test_plugin_info_async():
    """Test get_plugin_info_async method."""
    executor = PluginExecutor(use_plugin_manager=False)
    executor.plugins = {"mock_plugin": MockPlugin}
    executor._plugins_initialized = True

    info = await executor.get_plugin_info_async("mock_plugin")

    assert info["name"] == "mock_plugin"
    assert "input" in info["requirements"]
    assert "output" in info["outputs"]


@pytest.mark.asyncio()
async def test_plugin_not_found():
    """Test error handling when plugin is not found."""
    executor = PluginExecutor(use_plugin_manager=False)
    executor.plugins = {}
    executor._plugins_initialized = True

    with pytest.raises(ValueError, match="Plugin 'nonexistent' not found"):
        await executor.execute_plugin("nonexistent", {}, "/tmp/artifacts")


@pytest.mark.asyncio()
async def test_sandboxed_execution():
    """Test that sandboxed execution properly initializes plugins."""
    executor = PluginExecutor(use_plugin_manager=False, enable_sandbox=True)
    executor.plugins = {"mock_plugin": MockPlugin}
    executor._plugins_initialized = True

    # Mock sandboxed executor
    mock_sandboxed = AsyncMock()
    mock_sandboxed.execute_plugin_sandboxed = AsyncMock(
        return_value={"output": "sandboxed"}
    )
    executor.sandboxed_executor = mock_sandboxed

    # Mark plugin as external
    with patch.object(executor, "_is_external_plugin", return_value=True):
        result = await executor.execute_plugin(
            "mock_plugin", {"input": "test"}, "/tmp/artifacts"
        )

    assert result == {"output": "sandboxed"}
    mock_sandboxed.execute_plugin_sandboxed.assert_called_once()


@pytest.mark.asyncio()
async def test_ensure_plugins_initialized_idempotent():
    """Test that _ensure_plugins_initialized is idempotent."""
    executor = PluginExecutor(use_plugin_manager=True)

    # Mock the plugin manager
    mock_plugin_manager = AsyncMock()
    mock_plugin_manager.initialize = AsyncMock()
    mock_plugin_manager.get_all_plugins = MagicMock(return_value={"test": MockPlugin})
    executor.plugin_manager = mock_plugin_manager

    # Call multiple times
    await executor._ensure_plugins_initialized()
    await executor._ensure_plugins_initialized()
    await executor._ensure_plugins_initialized()

    # Should only initialize once
    mock_plugin_manager.initialize.assert_called_once()


@pytest.mark.asyncio()
async def test_fastapi_context_no_event_loop_error():
    """Test that plugin execution works correctly inside FastAPI context.

    This is a CRITICAL test that verifies the fix for TASK-20250120-01.
    It ensures that PluginExecutor methods can be called from within an
    existing event loop (like FastAPI/uvicorn) without RuntimeError.

    The previous implementation had sync wrappers that used asyncio.run(),
    which would fail with:
    "RuntimeError: asyncio.run() cannot be called from a running event loop"

    This test proves that issue has been resolved.
    """
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    app = FastAPI()

    @app.post("/execute-plugin")
    async def execute_plugin_endpoint(plugin_name: str, params: dict):
        executor = PluginExecutor(use_plugin_manager=False)
        executor.plugins = {"test_plugin": MockPlugin}
        executor._plugins_initialized = True

        # This should work without RuntimeError
        result = await executor.execute_plugin(
            plugin_name, params, "/tmp/test_artifacts"
        )
        return result

    @app.get("/plugin-info/{plugin_name}")
    async def get_plugin_info_endpoint(plugin_name: str):
        executor = PluginExecutor(use_plugin_manager=False)
        executor.plugins = {"test_plugin": MockPlugin}
        executor._plugins_initialized = True

        # This should work without RuntimeError
        info = await executor.get_plugin_info_async(plugin_name)
        return info

    # Test with TestClient (runs in event loop)
    with TestClient(app) as client:
        # Test execute_plugin
        response = client.post(
            "/execute-plugin?plugin_name=test_plugin", json={"input": "test"}
        )
        assert response.status_code == 200
        assert response.json() == {"output": "processed: test"}

        # Test get_plugin_info_async
        response = client.get("/plugin-info/test_plugin")
        assert response.status_code == 200
        info = response.json()
        assert info["name"] == "test_plugin"
        assert "input" in info["requirements"]
