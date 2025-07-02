from unittest.mock import MagicMock

import pytest
from pydantic import BaseModel

from src.core.artifact_manager import ArtifactManager  # For PipelineContext
from src.core.context import PipelineContext
from src.core.plugin_invoker import PluginInvoker
from src.plugins.plugin_base import PluginBase


# --- Mock Pydantic Models and Plugins ---
class MockInput(BaseModel):
    data: str


class MockPluginWithModernRun(PluginBase):
    InputModel = MockInput
    TYPE_DESCRIPTIONS = {"data": "Mock input data for testing"}

    async def run(self, context: PipelineContext) -> None:
        # Extract inputs from context using the standard plugin pattern
        data = context.get("data", "")
        # Put results in context instead of returning them
        context["processed"] = data
        context["from_context"] = context.task_id


class MockPluginWithModernSyncRun(PluginBase):
    InputModel = MockInput
    TYPE_DESCRIPTIONS = {"data": "Mock input data for testing"}

    async def run(self, context: PipelineContext) -> None:
        # Extract inputs from context using the standard plugin pattern
        data = context.get("data", "")
        # Put results in context instead of returning them
        context["processed_sync"] = data
        context["from_context_sync"] = context.task_id


class MockPluginWithContextOnlyRun(PluginBase):
    async def run(self, context: PipelineContext) -> None:
        context["from_context"] = context.task_id


class MockPluginWithContextOnlySyncRun(PluginBase):
    async def run(self, context: PipelineContext) -> None:
        context["from_context_sync"] = context.task_id


class PluginRaisesError(PluginBase):
    InputModel = MockInput
    TYPE_DESCRIPTIONS = {"data": "Mock input data for testing"}

    async def run(self, context: PipelineContext) -> None:
        raise ValueError("Plugin internal error")


# --- Fixtures ---
@pytest.fixture()
def invoker() -> PluginInvoker:
    return PluginInvoker()


@pytest.fixture()
def mock_context(tmp_path) -> PipelineContext:
    artifact_manager_mock = MagicMock(spec=ArtifactManager)
    # Configure get_task_dir to return a valid path for any task_id if needed by context internal ops
    artifact_manager_mock.get_task_dir.return_value = tmp_path
    return PipelineContext(
        task_id="test_task_invoker", artifact_manager=artifact_manager_mock
    )


# --- Test Cases ---
@pytest.mark.asyncio()
async def test_invoke_modern_async_plugin(
    invoker: PluginInvoker, mock_context: PipelineContext
):
    plugin = MockPluginWithModernRun()
    inputs_model = MockInput(data="modern_async_data")
    step_name = "modern_async_step"

    # Put the input data in context as the PluginInputResolver would do
    mock_context["data"] = inputs_model.data

    result = await invoker.invoke(
        plugin, mock_context, inputs_model, step_name=step_name
    )

    # Plugin should return None but put results in context
    assert result is None
    assert mock_context["processed"] == "modern_async_data"
    assert mock_context["from_context"] == "test_task_invoker"


@pytest.mark.asyncio()
async def test_invoke_modern_sync_plugin(
    invoker: PluginInvoker, mock_context: PipelineContext
):
    plugin = MockPluginWithModernSyncRun()
    inputs_model = MockInput(data="modern_sync_data")
    step_name = "modern_sync_step"

    # Put the input data in context as the PluginInputResolver would do
    mock_context["data"] = inputs_model.data

    result = await invoker.invoke(
        plugin, mock_context, inputs_model, step_name=step_name
    )

    # Plugin should return None but put results in context
    assert result is None
    assert mock_context["processed_sync"] == "modern_sync_data"
    assert mock_context["from_context_sync"] == "test_task_invoker"


@pytest.mark.asyncio()
async def test_invoke_context_only_async_plugin(
    invoker: PluginInvoker, mock_context: PipelineContext
):
    plugin = MockPluginWithContextOnlyRun()
    step_name = "context_only_async_step"

    result = await invoker.invoke(
        plugin, mock_context, inputs=None, step_name=step_name
    )
    assert result is None
    assert mock_context["from_context"] == "test_task_invoker"


@pytest.mark.asyncio()
async def test_invoke_context_only_sync_plugin(
    invoker: PluginInvoker, mock_context: PipelineContext
):
    plugin = MockPluginWithContextOnlySyncRun()
    step_name = "context_only_sync_step"

    result = await invoker.invoke(
        plugin, mock_context, inputs=None, step_name=step_name
    )
    assert result is None
    assert mock_context["from_context_sync"] == "test_task_invoker"


@pytest.mark.asyncio()
async def test_invoke_with_inputs_expects_basemodel_raises_typeerror(
    invoker: PluginInvoker, mock_context: PipelineContext
):
    plugin = MockPluginWithModernRun()
    inputs_dict = {"data": "wrong_type_for_modern"}  # This is a dict, not BaseModel
    step_name = "type_error_step"

    with pytest.raises(
        TypeError,
        match=r"PluginInvoker: Expected BaseModel or None, got <class 'dict'> for step 'type_error_step'",
    ):
        await invoker.invoke(plugin, mock_context, inputs_dict, step_name=step_name)  # type: ignore


@pytest.mark.asyncio()
async def test_invoke_plugin_raises_error(
    invoker: PluginInvoker, mock_context: PipelineContext
):
    plugin = PluginRaisesError()
    inputs_model = MockInput(data="test_error")
    step_name = "error_step"

    # Put the input data in context as the PluginInputResolver would do
    mock_context["data"] = inputs_model.data

    with pytest.raises(ValueError, match="Plugin internal error"):
        await invoker.invoke(plugin, mock_context, inputs_model, step_name=step_name)
