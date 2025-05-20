import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch, call
from typing import Dict, Any, Optional, Type, cast
import json
import inspect

from src.services.plugin_execution_service import PluginExecutionService
from src.core.dependency_container import DependencyContainer
from src.core.context import PipelineContext
from src.plugins.plugin_base import PluginBase, get_model_fields # Assuming get_model_fields is still relevant
from src.core.step_registry import StepRegistry
from src.core.task_manager import TaskManager
from src.core.artifact_manager import ArtifactManager
from pydantic import BaseModel, Field, ValidationError

# Mock classes for plugins and their Pydantic models
class MockInputModel(BaseModel):
    param1: str = Field(description="Mock input parameter 1")
    param2: int = Field(default=10, description="Mock input parameter 2")
    optional_param: Optional[str] = Field(default=None, description="Optional mock input parameter")

class MockOutputModel(BaseModel):
    result: str = Field(description="Mock output result string")
    value: int = Field(description="Mock output result value")

class MockPluginWithInputModel(PluginBase):
    InputModel: Optional[Type[BaseModel]] = MockInputModel
    OutputModel: Optional[Type[BaseModel]] = MockOutputModel
    TYPE_DESCRIPTIONS = {
        "param1": "Test parameter 1",
        "param2": "Test parameter 2",
        "optional_param": "An optional parameter",
        "result": "The result string",
        "value": "The result value"
    }

    async def run(self, inputs: MockInputModel, context: PipelineContext) -> MockOutputModel:
        # In a real test, this might be an AsyncMock
        if inputs.param1 == "fail_execution":
            raise ValueError("Simulated execution failure")
        return MockOutputModel(result=f"Processed {inputs.param1}", value=inputs.param2 * 2)

class MockPluginWithInputAttr(PluginBase):
    input: Optional[Type[BaseModel]] = MockInputModel
    OutputModel: Optional[Type[BaseModel]] = MockOutputModel
    TYPE_DESCRIPTIONS = {
        "param1": "Test parameter 1 for attr plugin",
        "param2": "Test parameter 2 for attr plugin",
        "optional_param": "An optional parameter for attr plugin",
        "result": "The result string for attr plugin",
        "value": "The result value for attr plugin"
    }

    async def run(self, inputs: MockInputModel, context: PipelineContext) -> MockOutputModel:
        return MockOutputModel(result=f"Processed_attr {inputs.param1}", value=inputs.param2 * 3)

class MockPluginNoInputModel(PluginBase):
    OutputModel: Optional[Type[BaseModel]] = MockOutputModel
    TYPE_DESCRIPTIONS = {
        "result": "The result string from no_input_model plugin",
        "value": "The result value from no_input_model plugin"
    }
    
    async def run(self, inputs: Dict[str, Any], context: PipelineContext) -> Dict[str, Any]:
        # Operates on dict inputs
        if inputs.get("param1") == "fail_dict_execution":
            raise ValueError("Simulated dict execution failure")
        return {"result": f"Dict processed {inputs.get('param1', 'default')}", "value": inputs.get('param2', 5) * 2}

class MockLegacyPlugin(PluginBase):
    requirements = ["legacy_param1"]
    outputs = ["legacy_result"] # For PluginExecutionService to potentially infer what to save from context
    TYPE_DESCRIPTIONS = {
        "legacy_param1": "Input parameter for legacy plugin",
        "legacy_result": "Output result from legacy plugin"
    }

    async def run(self, context: PipelineContext) -> None:
        val = context.get("legacy_param1", "default_legacy")
        if val == "fail_legacy_execution":
            raise ValueError("Simulated legacy execution failure")
        context["legacy_result"] = f"Legacy processed {val}"
        # This plugin modifies context directly, PluginExecutionService will try to save 'outputs.json' based on this.

class MockPluginGeneratesArtifacts(PluginBase):
    InputModel: Optional[Type[BaseModel]] = MockInputModel
    TYPE_DESCRIPTIONS = {
        "param1": "Input param1 for artifact generator",
        "param2": "Input param2 for artifact generator",
        "optional_param": "Optional input for artifact generator",
        "text_output": "Generated text output",
        "json_output": "Generated JSON output",
        "bool_output": "Generated boolean output",
        "int_output": "Generated integer output",
        "float_output": "Generated float output"
    }
    
    async def run(self, inputs: MockInputModel, context: PipelineContext) -> Dict[str, Any]: # Returns dict
        output_data = {
            "text_output": f"some text for {inputs.param1}",
            "json_output": {"data": inputs.param2, "source": inputs.param1},
            "bool_output": True,
            "int_output": 123,
            "float_output": 45.67
        }
        # PluginExecutionService will try to save these based on their type
        return output_data


@pytest.fixture
def mock_task_manager():
    tm = MagicMock(spec=TaskManager)
    tm.create_task = MagicMock(return_value="test_task_id_123")
    tm.update_step_progress = MagicMock()
    tm.update_task_status = MagicMock()
    tm.set_task_error = MagicMock()
    return tm

@pytest.fixture
def mock_artifact_manager():
    am = MagicMock(spec=ArtifactManager)
    am.save_artifact = AsyncMock() # Ensure this is AsyncMock
    return am

@pytest.fixture
def mock_step_registry():
    sr = MagicMock(spec=StepRegistry)
    # get_plugin will be configured per test
    return sr

@pytest.fixture
def mock_dependency_container(mock_task_manager, mock_artifact_manager, mock_step_registry):
    container = MagicMock(spec=DependencyContainer)
    container.get_task_manager = MagicMock(return_value=mock_task_manager)
    container.get_artifact_manager = MagicMock(return_value=mock_artifact_manager)
    container.get_step_registry = MagicMock(return_value=mock_step_registry)
    return container

@pytest.fixture
def service(mock_dependency_container):
    return PluginExecutionService(container=mock_dependency_container)

@pytest.fixture
def mock_pipeline_context(mock_artifact_manager):
    # Create a real PipelineContext but with a mocked artifact_manager
    # Tests can then verify calls to context.save_artifact more easily if needed,
    # or we can directly check mock_artifact_manager.save_artifact calls.
    ctx = PipelineContext(task_id="test_task_id_123", artifact_manager=mock_artifact_manager)
    return ctx

# --- Test Scenarios for PluginExecutionService.run_plugin_as_task ---

# We will start implementing tests one by one here.

@pytest.mark.asyncio
async def test_run_plugin_with_input_model_success(
    service: PluginExecutionService, 
    mock_step_registry: MagicMock,
    mock_task_manager: MagicMock,
    mock_artifact_manager: MagicMock,
    mock_pipeline_context: PipelineContext # Use the more concrete fixture
):
    """Test scenario 1: Plugin with InputModel, successful execution."""
    plugin_id = "plugin_with_model"
    inputs_dict = {"param1": "test_value", "param2": 5}
    config_dict = {"some_config_key": "some_config_value"}

    mock_plugin_instance = MockPluginWithInputModel(config=config_dict) # Pass config here
    mock_step_registry.get_plugin = MagicMock(return_value=mock_plugin_instance)
    
    # Patch asyncio.create_task to run the coroutine immediately
    with patch('asyncio.create_task', side_effect=lambda coro, name: asyncio.ensure_future(coro)) as mock_create_task:
        task_id = await service.run_plugin_as_task(plugin_id, inputs_dict, config_dict)
        await asyncio.sleep(0.01) # Allow the background task to run

    assert task_id == "test_task_id_123"
    mock_task_manager.create_task.assert_called_once_with(
        pipeline_id=f"plugin_run:{plugin_id}", 
        params={"plugin_id": plugin_id, "inputs": inputs_dict, "config": config_dict}
    )
    
    # Check that the plugin's run method was called via _execute_plugin_logic
    # This part is tricky as run is on an instance. We can mock the run method on the specific instance.
    # For now, let's verify task manager calls which indicate success/failure.

    mock_task_manager.update_step_progress.assert_any_call(task_id, plugin_id, "running")
    mock_task_manager.update_step_progress.assert_any_call(task_id, plugin_id, "completed")
    mock_task_manager.update_task_status.assert_called_with(task_id, "completed")
    mock_task_manager.set_task_error.assert_not_called()

    # Verify artifact saving (outputs.json and individual text files)
    expected_output_model = MockOutputModel(result="Processed test_value", value=10)
    # expected_outputs_json_str = expected_output_model.model_dump_json(indent=2)
    
    # Check for outputs.json
    # The call to save_artifact is `await context.save_artifact(...)`
    # which in turn calls `await self.artifact_manager.save_artifact(...)`
    # So we check mock_artifact_manager
    
    # # Correct call for outputs.json
    # outputs_json_call = call(
    #     task_id, 
    #     "outputs.json", 
    #     expected_outputs_json_str, 
    #     # subdir=None, # No subdir for outputs.json itself
    #     # content_type=None # No specific content_type for generic json dump
    # )
    # # Correct call for result.txt
    # result_txt_call = call(task_id, "result.txt", "Processed test_value")
    # # Correct call for value.txt
    # value_txt_call = call(task_id, "value.txt", "10")

    # Check if these calls are present in the list of actual calls
    # Need to be careful about subdir and content_type defaults
    # The actual call from plugin_execution_service for outputs.json is specific
    # `await context.save_artifact("outputs.json", json.dumps(final_outputs, indent=2))`
    # The actual call for individual fields is: `await context.save_artifact(f"{key}.txt", str(value))`

    # Check that save_artifact was called for outputs.json
    # The content of outputs.json will be the model_dump of the MockOutputModel instance
    found_outputs_json = False
    found_result_txt = False
    found_value_txt = False

    # We need to inspect the calls made to mock_pipeline_context.artifact_manager.save_artifact
    # The mock_pipeline_context itself has the mocked artifact_manager
    for actual_call in mock_pipeline_context.artifact_manager.save_artifact.call_args_list:
        args, _ = actual_call
        if args[0] == task_id and args[1] == "outputs.json":
            assert json.loads(args[2]) == expected_output_model.model_dump(mode='json')
            found_outputs_json = True
        elif args[0] == task_id and args[1] == "result.txt" and args[2] == "Processed test_value":
            found_result_txt = True
        elif args[0] == task_id and args[1] == "value.txt" and args[2] == str(10):
            found_value_txt = True
            
    assert found_outputs_json, "outputs.json was not saved correctly"
    assert found_result_txt, "result.txt was not saved correctly"
    assert found_value_txt, "value.txt was not saved correctly"


@pytest.mark.asyncio
async def test_run_plugin_with_input_model_execution_failure(
    service: PluginExecutionService, 
    mock_step_registry: MagicMock,
    mock_task_manager: MagicMock,
    mock_artifact_manager: MagicMock # Added to parameters
):
    """Test scenario 1b: Plugin with InputModel, execution fails."""
    plugin_id = "plugin_with_model_fail"
    inputs_dict = {"param1": "fail_execution", "param2": 5} # param1 will cause failure
    config_dict = {"key": "value"}

    # MockPluginWithInputModel will raise ValueError if inputs.param1 == "fail_execution"
    mock_plugin_instance = MockPluginWithInputModel(config=config_dict)
    mock_step_registry.get_plugin = MagicMock(return_value=mock_plugin_instance)
    
    with patch('asyncio.create_task', side_effect=lambda coro, name: asyncio.ensure_future(coro)) as mock_create_task:
        task_id = await service.run_plugin_as_task(plugin_id, inputs_dict, config_dict)
        await asyncio.sleep(0.01) # Allow background task to run

    assert task_id == "test_task_id_123"
    mock_task_manager.create_task.assert_called_once()
    
    mock_task_manager.update_step_progress.assert_any_call(task_id, plugin_id, "running")
    mock_task_manager.update_step_progress.assert_any_call(task_id, plugin_id, "failed", error="Plugin execution error: Simulated execution failure")
    mock_task_manager.update_task_status.assert_called_with(task_id, "failed")
    mock_task_manager.set_task_error.assert_called_once_with(task_id, "Plugin execution error: Simulated execution failure")
    
    # Ensure artifacts like outputs.json were not attempted to be saved after failure
    # by checking that save_artifact was not called with "outputs.json"
    # Note: context.save_artifact might be called by the plugin BEFORE it fails.
    # The PluginExecutionService saves outputs.json *after* the plugin run.
    
    # We check that `artifact_manager.save_artifact` (via context) wasn't called for 'outputs.json'
    # by the service itself. If the plugin saves something before failing, that's plugin behavior.
    save_artifact_calls = mock_artifact_manager.save_artifact.call_args_list
    found_outputs_json_save = False
    for call_args_tuple in save_artifact_calls:
        if call_args_tuple[0][1] == 'outputs.json': # name is the second argument
            found_outputs_json_save = True
            break
    assert not found_outputs_json_save, "outputs.json should not be saved by the service on execution failure"


@pytest.mark.asyncio
async def test_run_plugin_with_input_attr_success(
    service: PluginExecutionService, 
    mock_step_registry: MagicMock,
    mock_task_manager: MagicMock,
    mock_artifact_manager: MagicMock,
    mock_pipeline_context: PipelineContext 
):
    """Test scenario 2: Plugin with InputModel (defined as input = MyModel), success."""
    plugin_id = "plugin_with_input_attr"
    inputs_dict = {"param1": "attr_value", "param2": 3}
    config_dict = {"cfg_key": "cfg_val"}

    mock_plugin_instance = MockPluginWithInputAttr(config=config_dict)
    mock_step_registry.get_plugin = MagicMock(return_value=mock_plugin_instance)
    
    with patch('asyncio.create_task', side_effect=lambda coro, name: asyncio.ensure_future(coro)) as mock_create_task:
        task_id = await service.run_plugin_as_task(plugin_id, inputs_dict, config_dict)
        await asyncio.sleep(0.01)

    assert task_id == "test_task_id_123"
    mock_task_manager.create_task.assert_called_once_with(
        pipeline_id=f"plugin_run:{plugin_id}", 
        params={"plugin_id": plugin_id, "inputs": inputs_dict, "config": config_dict}
    )
    
    mock_task_manager.update_step_progress.assert_any_call(task_id, plugin_id, "running")
    mock_task_manager.update_step_progress.assert_any_call(task_id, plugin_id, "completed")
    mock_task_manager.update_task_status.assert_called_with(task_id, "completed")
    mock_task_manager.set_task_error.assert_not_called()

    expected_output_model = MockOutputModel(result="Processed_attr attr_value", value=9)
    
    found_outputs_json = False
    found_result_txt = False
    found_value_txt = False

    for actual_call in mock_pipeline_context.artifact_manager.save_artifact.call_args_list:
        args, _ = actual_call
        if args[0] == task_id and args[1] == "outputs.json":
            assert json.loads(args[2]) == expected_output_model.model_dump(mode='json')
            found_outputs_json = True
        elif args[0] == task_id and args[1] == "result.txt" and args[2] == "Processed_attr attr_value":
            found_result_txt = True
        elif args[0] == task_id and args[1] == "value.txt" and args[2] == str(9):
            found_value_txt = True
            
    assert found_outputs_json, "outputs.json was not saved correctly for input_attr plugin"
    assert found_result_txt, "result.txt was not saved correctly for input_attr plugin"
    assert found_value_txt, "value.txt was not saved correctly for input_attr plugin"


@pytest.mark.asyncio
async def test_run_plugin_no_input_model_success(
    service: PluginExecutionService, 
    mock_step_registry: MagicMock,
    mock_task_manager: MagicMock,
    mock_pipeline_context: PipelineContext
):
    """Test scenario 3: Plugin without InputModel, inputs as dict, success."""
    plugin_id = "plugin_no_model"
    inputs_dict = {"param1": "dict_val", "param2": 7}
    config_dict = {"c": "d"}

    mock_plugin_instance = MockPluginNoInputModel(config=config_dict)
    # Mock the run method to spy on it, as its signature expects dict
    mock_plugin_instance.run = AsyncMock(wraps=mock_plugin_instance.run)
    mock_step_registry.get_plugin = MagicMock(return_value=mock_plugin_instance)
    
    with patch('asyncio.create_task', side_effect=lambda coro, name: asyncio.ensure_future(coro)) as mock_create_task:
        task_id = await service.run_plugin_as_task(plugin_id, inputs_dict, config_dict)
        await asyncio.sleep(0.01)

    assert task_id == "test_task_id_123"
    mock_task_manager.create_task.assert_called_once()

    # Verify the plugin's run method was called with the raw dictionary
    # and the context includes the original inputs dict.
    # The service logic updates context with original_inputs_dict.
    # The run method in MockPluginNoInputModel expects `inputs: Dict[str, Any]`
    
    # Check that the `run` method on the instance was called
    # The _execute_plugin_logic should have passed inputs_dict as the 'inputs' arg to run()
    # and the context object.
    
    # Get the context that would have been passed to the plugin
    # PluginExecutionService updates the context with original_inputs_dict
    # capture_context = None
    # for call_args_tuple in mock_plugin_instance.run.call_args_list:
    #     args, kwargs = call_args_tuple
    #     if 'context' in kwargs:
    #         capture_context = kwargs['context']
    #     elif len(args) > 1 and isinstance(args[1], PipelineContext):
    #          capture_context = args[1]
    # assert capture_context is not None
    # for k, v in inputs_dict.items():
    #     assert capture_context.get(k) == v
    
    # More directly check the call to plugin_instance.run
    # The service should call it with inputs=inputs_dict (original) and context=... 
    # after trying and failing to find a Pydantic model.
    assert mock_plugin_instance.run.call_count == 1
    called_args, called_kwargs = mock_plugin_instance.run.call_args
    assert called_kwargs.get('inputs') == inputs_dict
    assert isinstance(called_kwargs.get('context'), PipelineContext)
    # And ensure context contains the inputs
    assert called_kwargs.get('context').get("param1") == "dict_val"

    mock_task_manager.update_step_progress.assert_any_call(task_id, plugin_id, "running")
    mock_task_manager.update_step_progress.assert_any_call(task_id, plugin_id, "completed")
    mock_task_manager.update_task_status.assert_called_with(task_id, "completed")
    mock_task_manager.set_task_error.assert_not_called()

    # Expected output from MockPluginNoInputModel
    expected_output_dict = {"result": "Dict processed dict_val", "value": 14}
    
    found_outputs_json = False
    found_result_txt = False
    found_value_txt = False

    for actual_call in mock_pipeline_context.artifact_manager.save_artifact.call_args_list:
        args, _ = actual_call
        if args[0] == task_id and args[1] == "outputs.json":
            assert json.loads(args[2]) == expected_output_dict
            found_outputs_json = True
        elif args[0] == task_id and args[1] == "result.txt" and args[2] == "Dict processed dict_val":
            found_result_txt = True
        elif args[0] == task_id and args[1] == "value.txt" and args[2] == str(14):
            found_value_txt = True
            
    assert found_outputs_json, "outputs.json was not saved correctly for no_model plugin"
    assert found_result_txt, "result.txt was not saved correctly for no_model plugin"
    assert found_value_txt, "value.txt was not saved correctly for no_model plugin"


@pytest.mark.asyncio
async def test_run_legacy_plugin_success(
    service: PluginExecutionService, 
    mock_step_registry: MagicMock,
    mock_task_manager: MagicMock,
    mock_pipeline_context: PipelineContext # Re-use the fixture that has mocked artifact_manager
):
    """Test scenario 4: Legacy plugin (run(self, context: PipelineContext)), success."""
    plugin_id = "legacy_plugin"
    # For legacy plugins, inputs are expected to be in the context directly.
    # The PluginExecutionService puts the `inputs_dict` into the context.
    inputs_dict = {"legacy_param1": "legacy_val"} 
    config_dict = {"legacy_cfg": "cfg_data"}

    mock_plugin_instance = MockLegacyPlugin(config=config_dict)
    mock_plugin_instance.run = AsyncMock(wraps=mock_plugin_instance.run) # Spy on run
    mock_step_registry.get_plugin = MagicMock(return_value=mock_plugin_instance)
    
    with patch('asyncio.create_task', side_effect=lambda coro, name: asyncio.ensure_future(coro)) as mock_create_task:
        task_id = await service.run_plugin_as_task(plugin_id, inputs_dict, config_dict)
        # We need to wait for the internal _execute_plugin_logic to complete.
        # This task updates the context and then calls plugin.run(context=updated_context)
        await asyncio.sleep(0.01)

    assert task_id == "test_task_id_123"
    mock_task_manager.create_task.assert_called_once()

    # Verify plugin's run method was called correctly
    # It should be called only with `context` as a keyword argument or positional argument
    # The PluginExecutionService identifies legacy plugins by signature (no 'inputs' param)
    # and calls `plugin_instance.run(context=context)`
    assert mock_plugin_instance.run.call_count == 1
    called_args, called_kwargs = mock_plugin_instance.run.call_args
    
    # The service calls run(inputs=..., context=...) but inputs might be the original dict if no model found
    # For a true legacy plugin (no 'inputs' param in signature), the current service logic
    # would still pass `inputs=original_inputs_dict` if `has_inputs_param` is true based on inspect.
    # The MockLegacyPlugin.run doesn't declare `inputs` in its signature.
    # The `PluginExecutionService` current logic for calling run is:
    #   `plugin_output_model = await plugin_instance.run(inputs=temp_inputs_arg, context=temp_context_arg)`
    # This means it *always* passes `inputs` and `context` if the mock plugin run signature was `run(self, inputs, context)`
    # If the mock plugin is `run(self, context)`, inspect would show `has_inputs_param = False`.
    # Let's refine this test based on how `_execute_plugin_logic` actually calls it.

    # Based on PluginExecutionService logic: if `has_inputs_param` is false, 
    # it will be `plugin_instance.run(context=context_arg_for_plugin)` effectively, 
    # as `inputs` won't be in `call_args` if not in signature of `plugin_instance.run`
    # Our MockLegacyPlugin.run is `async def run(self, context: PipelineContext) -> None:`
    # So, `inspect.signature(mock_plugin_instance.run).parameters` should not have 'inputs'.
    
    sig = inspect.signature(MockLegacyPlugin.run) # Inspect the actual method
    assert 'inputs' not in sig.parameters
    assert 'context' in sig.parameters

    # The PluginExecutionService logic: 
    # call_args = {}
    # if has_context_param: call_args['context'] = context_arg_for_plugin
    # if has_inputs_param: call_args['inputs'] = processed_inputs_payload OR original_inputs_dict
    # await plugin_instance.run(**call_args)
    # So, for MockLegacyPlugin, it should be called as run(context=...)
    assert 'inputs' not in called_kwargs # Should not be passed if not in sig
    assert isinstance(called_kwargs.get('context'), PipelineContext)
    
    # And the context passed to it should contain the original inputs_dict items
    passed_context_to_plugin = called_kwargs.get('context')
    assert passed_context_to_plugin.get("legacy_param1") == "legacy_val"
    
    mock_task_manager.update_step_progress.assert_any_call(task_id, plugin_id, "running")
    mock_task_manager.update_step_progress.assert_any_call(task_id, plugin_id, "completed")
    mock_task_manager.update_task_status.assert_called_with(task_id, "completed")
    mock_task_manager.set_task_error.assert_not_called()

    # Expected output from MockLegacyPlugin (it modifies context)
    # PluginExecutionService saves context["legacy_result"] into "legacy_result.txt"
    # and also `outputs.json` will contain `{"legacy_result": "Legacy processed legacy_val"}` 
    # because it falls back to `plugin_instance.outputs` if result is not a Pydantic model.

    expected_outputs_json_content = {"legacy_result": "Legacy processed legacy_val"}
    
    found_outputs_json = False
    found_legacy_result_txt = False

    for actual_call in mock_pipeline_context.artifact_manager.save_artifact.call_args_list:
        args, _ = actual_call
        if args[0] == task_id and args[1] == "outputs.json":
            assert json.loads(args[2]) == expected_outputs_json_content
            found_outputs_json = True
        elif args[0] == task_id and args[1] == "legacy_result.txt" and args[2] == "Legacy processed legacy_val":
            found_legacy_result_txt = True
            
    assert found_outputs_json, "outputs.json was not saved correctly for legacy plugin"
    assert found_legacy_result_txt, "legacy_result.txt was not saved correctly for legacy plugin"


@pytest.mark.asyncio
async def test_run_plugin_input_validation_failure(
    service: PluginExecutionService, 
    mock_step_registry: MagicMock,
    mock_task_manager: MagicMock,
    mock_artifact_manager: MagicMock # Ensure this is available for consistency, though not directly checked for saves
):
    """Test scenario 5: Input validation failure for Pydantic InputModel."""
    plugin_id = "plugin_validation_fail"
    # `param1` is required by MockInputModel but not provided here.
    # `param2` is provided as a string, but expects int.
    inputs_dict = {"param2": "not_an_int", "optional_param": "some_value"}
    config_dict = {}

    mock_plugin_instance = MockPluginWithInputModel(config=config_dict) # Uses MockInputModel
    mock_step_registry.get_plugin = MagicMock(return_value=mock_plugin_instance)
    
    with patch('asyncio.create_task', side_effect=lambda coro, name: asyncio.ensure_future(coro)) as mock_create_task:
        task_id = await service.run_plugin_as_task(plugin_id, inputs_dict, config_dict)
        await asyncio.sleep(0.01) # Allow background task to run

    assert task_id == "test_task_id_123"
    mock_task_manager.create_task.assert_called_once()
    
    # The _execute_plugin_logic should catch the Pydantic ValidationError
    # It should call update_step_progress with "failed" and the error
    # It should call update_task_status with "failed"
    # It should call set_task_error with the validation error message

    # Check that update_step_progress was called with status "failed"
    # The exact error message from Pydantic can be long and complex. 
    # We'll check that the error message contains key information.
    
    # Find the call to update_step_progress with status 'failed'
    failed_step_progress_call = None
    for call_args_tuple in mock_task_manager.update_step_progress.call_args_list:
        args, kwargs = call_args_tuple
        if args[0] == task_id and args[1] == plugin_id and args[2] == "failed":
            failed_step_progress_call = call_args_tuple
            break
    
    assert failed_step_progress_call is not None, "update_step_progress with status 'failed' not called"
    
    # Check the error message in the call (it's in kwargs['error'] or args[3])
    error_message_in_step_progress = failed_step_progress_call[1].get('error', failed_step_progress_call[0][3] if len(failed_step_progress_call[0]) > 3 else None)
    assert error_message_in_step_progress is not None
    assert "Input validation error:" in error_message_in_step_progress
    # Pydantic v2 errors usually mention field and type
    assert "param1" in error_message_in_step_progress # Missing field
    assert "Field required" in error_message_in_step_progress # For missing param1
    assert "param2" in error_message_in_step_progress # Wrong type for param2
    assert "Input should be a valid integer" in error_message_in_step_progress # For param2 type error

    mock_task_manager.update_task_status.assert_called_with(task_id, "failed")
    
    # Check the error message in set_task_error
    # It should also contain the validation error details
    assert mock_task_manager.set_task_error.call_count == 1
    set_error_args, _ = mock_task_manager.set_task_error.call_args
    assert set_error_args[0] == task_id
    assert "Input validation error:" in set_error_args[1]
    assert "param1" in set_error_args[1]
    assert "Field required" in set_error_args[1]
    assert "param2" in set_error_args[1]
    assert "Input should be a valid integer" in set_error_args[1]
    
    # Ensure plugin's run method was NOT called
    # To do this, if plugin_instance was an actual mock, we'd check its run method.
    # Since it's a real instance, we can infer this by checking that 'completed' step progress was not called.
    completed_step_progress_called = any(
        cargs[0] == task_id and cargs[1] == plugin_id and cargs[2] == "completed"
        for cargs, _ in mock_task_manager.update_step_progress.call_args_list
    )
    assert not completed_step_progress_called, "Plugin run should not complete if validation fails."

    # Ensure no artifacts like outputs.json were saved
    save_artifact_calls = mock_artifact_manager.save_artifact.call_args_list
    found_outputs_json_save = any(call_tuple[0][1] == 'outputs.json' for call_tuple in save_artifact_calls)
    assert not found_outputs_json_save, "outputs.json should not be saved on input validation failure"

@pytest.mark.asyncio
async def test_run_plugin_artifact_generation_and_registration(
    service: PluginExecutionService, 
    mock_step_registry: MagicMock,
    mock_task_manager: MagicMock,
    mock_pipeline_context: PipelineContext # Use the fixture with mocked artifact_manager
):
    """Test scenario 6: Artifact generation and registration by PluginExecutionService."""
    plugin_id = "plugin_generates_artifacts"
    inputs_dict = {"param1": "artifact_test", "param2": 100}
    config_dict = {}

    mock_plugin_instance = MockPluginGeneratesArtifacts(config=config_dict)
    mock_step_registry.get_plugin = MagicMock(return_value=mock_plugin_instance)
    
    with patch('asyncio.create_task', side_effect=lambda coro, name: asyncio.ensure_future(coro)) as mock_create_task:
        task_id = await service.run_plugin_as_task(plugin_id, inputs_dict, config_dict)
        await asyncio.sleep(0.01)

    assert task_id == "test_task_id_123"
    mock_task_manager.create_task.assert_called_once()
    mock_task_manager.update_step_progress.assert_any_call(task_id, plugin_id, "completed")
    mock_task_manager.update_task_status.assert_called_with(task_id, "completed")

    # Expected output from MockPluginGeneratesArtifacts
    expected_plugin_output_dict = {
        "text_output": "some text for artifact_test",
        "json_output": {"data": 100, "source": "artifact_test"},
        "bool_output": True,
        "int_output": 123,
        "float_output": 45.67
    }

    # Verify calls to artifact_manager.save_artifact made via the context
    # The PluginExecutionService saves 'outputs.json' and then individual .txt files for simple types.
    saved_artifacts_R = {}
    for actual_call in mock_pipeline_context.artifact_manager.save_artifact.call_args_list:
        args, _ = actual_call
        assert args[0] == task_id # task_id should be the first arg
        saved_artifacts_R[args[1]] = args[2] # Store filename: content

    # 1. Check outputs.json
    assert "outputs.json" in saved_artifacts_R
    assert json.loads(saved_artifacts_R["outputs.json"]) == expected_plugin_output_dict

    # 2. Check individual .txt files for simple types
    assert "text_output.txt" in saved_artifacts_R
    assert saved_artifacts_R["text_output.txt"] == "some text for artifact_test"
    
    assert "bool_output.txt" in saved_artifacts_R
    assert saved_artifacts_R["bool_output.txt"] == str(True)
    
    assert "int_output.txt" in saved_artifacts_R
    assert saved_artifacts_R["int_output.txt"] == str(123)
    
    assert "float_output.txt" in saved_artifacts_R
    assert saved_artifacts_R["float_output.txt"] == str(45.67)

    # 3. Check that complex types (like json_output dict) are NOT saved as individual .txt files
    assert "json_output.txt" not in saved_artifacts_R
    
    # The TaskManager is responsible for linking these artifacts to the task history.
    # This test focuses on PluginExecutionService telling ArtifactManager (via context) to save them.
    # The actual registration in task_history.json would be part of TaskManager's own tests
    # or an integration test involving both.
    # Here, we just ensure the save calls were made correctly.

@pytest.mark.asyncio
async def test_run_plugin_unexpected_error(
    service: PluginExecutionService, 
    mock_step_registry: MagicMock,
    mock_task_manager: MagicMock,
    mock_artifact_manager: MagicMock
):
    """Test scenario 7: Plugin execution raises an unexpected error."""
    plugin_id = "plugin_unexpected_fail"
    inputs_dict = {"param1": "any_value"}
    config_dict = {}

    mock_plugin_instance = MockPluginWithInputModel(config=config_dict) # Can reuse any mock plugin
    # Make the run method itself raise an unhandled exception
    mock_plugin_instance.run = AsyncMock(side_effect=RuntimeError("A very unexpected runtime error!"))
    mock_step_registry.get_plugin = MagicMock(return_value=mock_plugin_instance)
    
    with patch('asyncio.create_task', side_effect=lambda coro, name: asyncio.ensure_future(coro)) as mock_create_task:
        task_id = await service.run_plugin_as_task(plugin_id, inputs_dict, config_dict)
        await asyncio.sleep(0.01) 

    assert task_id == "test_task_id_123"
    mock_task_manager.create_task.assert_called_once()
    
    # Check TaskManager calls for failure
    mock_task_manager.update_step_progress.assert_any_call(task_id, plugin_id, "running")
    mock_task_manager.update_step_progress.assert_any_call(
        task_id, 
        plugin_id, 
        "failed", 
        error="Plugin execution error: A very unexpected runtime error!"
    )
    mock_task_manager.update_task_status.assert_called_with(task_id, "failed")
    mock_task_manager.set_task_error.assert_called_once_with(
        task_id, 
        "Plugin execution error: A very unexpected runtime error!"
    )

    # Ensure no artifacts like outputs.json were saved by the service
    save_artifact_calls = mock_artifact_manager.save_artifact.call_args_list
    found_outputs_json_save = any(call_tuple[0][1] == 'outputs.json' for call_tuple in save_artifact_calls)
    assert not found_outputs_json_save, "outputs.json should not be saved on an unexpected runtime error"

# Placeholder for other tests
def test_placeholder_true():
    assert True 