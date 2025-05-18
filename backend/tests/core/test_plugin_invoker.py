import pytest
from unittest.mock import MagicMock, AsyncMock
from typing import Any, Dict, Optional, Union

from pydantic import BaseModel

from src.core.plugin_invoker import PluginInvoker
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager # For PipelineContext

# --- Mock Pydantic Models and Plugins ---
class MockInput(BaseModel):
    data: str

class MockPluginWithModernRun(PluginBase):
    async def run(self, inputs: MockInput, context: PipelineContext) -> Dict[str, Any]:
        return {"processed": inputs.data, "from_context": context.task_id}

class MockPluginWithModernSyncRun(PluginBase):
    def run(self, inputs: MockInput, context: PipelineContext) -> Dict[str, Any]:
        return {"processed_sync": inputs.data, "from_context_sync": context.task_id}

class MockPluginWithLegacyRun(PluginBase):
    async def run(self, context: PipelineContext, **kwargs) -> Dict[str, Any]:
        return {"legacy_processed": kwargs.get("input_key", "default"), "task_id": context.task_id, "all_kwargs": list(kwargs.keys())}

class MockPluginWithLegacySyncRun(PluginBase):
    def run(self, context: PipelineContext, **kwargs) -> Dict[str, Any]:
        return {"legacy_sync_processed": kwargs.get("input_key", "default_sync"), "task_id_sync": context.task_id, "all_kwargs_sync": list(kwargs.keys())}

class LegacyAdapterPlugin(PluginBase):
    is_legacy_adapter = True # Mark as adapter
    async def run(self, context: PipelineContext) -> Dict[str, Any]: # Adapter might only take context
        return {"adapter_data": context.task_id}

class PluginRaisesError(PluginBase):
    async def run(self, inputs: MockInput, context: PipelineContext):
        raise ValueError("Plugin internal error")

# --- Fixtures ---
@pytest.fixture
def invoker() -> PluginInvoker:
    return PluginInvoker()

@pytest.fixture
def mock_context(tmp_path) -> PipelineContext:
    artifact_manager_mock = MagicMock(spec=ArtifactManager)
    # Configure get_task_dir to return a valid path for any task_id if needed by context internal ops
    artifact_manager_mock.get_task_dir.return_value = tmp_path 
    return PipelineContext(task_id="test_task_invoker", artifact_manager=artifact_manager_mock)

# --- Test Cases ---
@pytest.mark.asyncio
async def test_invoke_modern_async_plugin(invoker: PluginInvoker, mock_context: PipelineContext):
    plugin = MockPluginWithModernRun()
    inputs_model = MockInput(data="modern_async_data")
    step_name = "modern_async_step"

    result = await invoker.invoke(plugin, mock_context, inputs_model, is_modern_call=True, step_name=step_name)
    assert result == {"processed": "modern_async_data", "from_context": "test_task_invoker"}

@pytest.mark.asyncio
async def test_invoke_modern_sync_plugin(invoker: PluginInvoker, mock_context: PipelineContext):
    plugin = MockPluginWithModernSyncRun()
    inputs_model = MockInput(data="modern_sync_data")
    step_name = "modern_sync_step"

    result = await invoker.invoke(plugin, mock_context, inputs_model, is_modern_call=True, step_name=step_name)
    assert result == {"processed_sync": "modern_sync_data", "from_context_sync": "test_task_invoker"}

@pytest.mark.asyncio
async def test_invoke_legacy_async_plugin_with_dict_inputs(invoker: PluginInvoker, mock_context: PipelineContext):
    plugin = MockPluginWithLegacyRun()
    inputs_dict = {"input_key": "legacy_async_data"}
    step_name = "legacy_async_step_dict"

    result = await invoker.invoke(plugin, mock_context, inputs_dict, is_modern_call=False, step_name=step_name)
    assert result["legacy_processed"] == "legacy_async_data"
    assert result["task_id"] == "test_task_invoker"
    assert "input_key" in result["all_kwargs"]

@pytest.mark.asyncio
async def test_invoke_legacy_async_plugin_with_model_inputs_gets_dumped(invoker: PluginInvoker, mock_context: PipelineContext):
    """Test that if a BaseModel is passed as inputs for a legacy call, it gets model_dumped."""
    plugin = MockPluginWithLegacyRun()
    # This scenario: DAGExecutor determined legacy call, but PluginInputResolver returned a model
    inputs_model = MockInput(data="legacy_model_dump_data") 
    step_name = "legacy_async_step_model_dump"

    result = await invoker.invoke(plugin, mock_context, inputs_model, is_modern_call=False, step_name=step_name)
    # The mock plugin's run method will receive model_dumped dict in kwargs
    assert result["legacy_processed"] == "default" # As MockInput fields don't match input_key
    assert "data" in result["all_kwargs"] # Check that model fields are in kwargs
    assert result["task_id"] == "test_task_invoker"

@pytest.mark.asyncio
async def test_invoke_legacy_sync_plugin(invoker: PluginInvoker, mock_context: PipelineContext):
    plugin = MockPluginWithLegacySyncRun()
    inputs_dict = {"input_key": "legacy_sync_data"}
    step_name = "legacy_sync_step"

    result = await invoker.invoke(plugin, mock_context, inputs_dict, is_modern_call=False, step_name=step_name)
    assert result["legacy_sync_processed"] == "legacy_sync_data"
    assert result["task_id_sync"] == "test_task_invoker"
    assert "input_key" in result["all_kwargs_sync"]

@pytest.mark.asyncio
async def test_invoke_modern_call_expects_basemodel_raises_typeerror(invoker: PluginInvoker, mock_context: PipelineContext):
    plugin = MockPluginWithModernRun()
    inputs_dict = {"data": "wrong_type_for_modern"}
    step_name = "modern_type_error_step"

    with pytest.raises(TypeError, match=r"PluginInvoker: Modern (async|sync) call expected BaseModel, got <class 'dict'> for step 'modern_type_error_step'"):
        await invoker.invoke(plugin, mock_context, inputs_dict, is_modern_call=True, step_name=step_name)

@pytest.mark.asyncio
async def test_invoke_legacy_adapter_plugin(invoker: PluginInvoker, mock_context: PipelineContext):
    plugin = LegacyAdapterPlugin()
    # Inputs for adapter might be None or ignored, is_modern_call might be True from DAGExecutor
    step_name = "legacy_adapter_step"

    result = await invoker.invoke(plugin, mock_context, inputs=None, is_modern_call=True, step_name=step_name)
    assert result == {"adapter_data": "test_task_invoker"}

    result_false_flag = await invoker.invoke(plugin, mock_context, inputs={"ignored": True}, is_modern_call=False, step_name=step_name)
    assert result_false_flag == {"adapter_data": "test_task_invoker"}

@pytest.mark.asyncio
async def test_invoke_plugin_raises_error(invoker: PluginInvoker, mock_context: PipelineContext):
    plugin = PluginRaisesError()
    inputs_model = MockInput(data="test_error")
    step_name = "error_step"

    with pytest.raises(ValueError, match="Plugin internal error"):
        await invoker.invoke(plugin, mock_context, inputs_model, is_modern_call=True, step_name=step_name)

@pytest.mark.asyncio
async def test_invoke_legacy_plugin_with_no_inputs_provided(invoker: PluginInvoker, mock_context: PipelineContext):
    plugin = MockPluginWithLegacyRun()
    step_name = "legacy_no_inputs_step"

    # Call with inputs=None
    result = await invoker.invoke(plugin, mock_context, inputs=None, is_modern_call=False, step_name=step_name)
    assert result["legacy_processed"] == "default"
    assert result["task_id"] == "test_task_invoker"
    assert not result["all_kwargs"] # kwargs should be empty 