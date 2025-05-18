# tests/core/test_dag_executor_integration.py

import asyncio
import pytest
from typing import Any, Dict, List, Optional, Type
from pydantic import BaseModel

from src.core.step_config import StepConfig
from src.core.dag_executor import DAGExecutor
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager
from src.core.step_registry import StepRegistry
from src.plugins.plugin_base import PluginBase
from src.core.dependency_container import DependencyContainer

# --- Mock Plugins ---

class MockPluginInput(BaseModel):
    input_value: Optional[str] = None
    required_input: str = "default"

class MockPluginOutput(BaseModel):
    output_value: str

class MockPluginBase(PluginBase):
    InputModel: Optional[Type[BaseModel]] = None
    OutputModel: Optional[Type[BaseModel]] = None
    ConfigModel: Optional[Type[BaseModel]] = None

    def __init__(self, config: Optional[Dict[str, Any]] = None, context_updates: Optional[Dict[str, Any]] = None, output_value: Optional[Any]=None, **kwargs):
        super().__init__(config=config, **kwargs)
        self._context_updates = context_updates or {}
        self._output_value = output_value

    async def run(self, inputs: Optional[BaseModel], context: PipelineContext) -> Optional[BaseModel]:
        for key, value in self._context_updates.items():
            context[key] = value
        if self.OutputModel and self._output_value is not None:
            if isinstance(self._output_value, dict):
                return self.OutputModel(**self._output_value)
            elif isinstance(self._output_value, self.OutputModel):
                return self._output_value
        return None

class SimplePluginAInput(BaseModel):
    pass

class SimplePluginAOutput(BaseModel):
    plugin_a_result: str

class SimplePluginA(MockPluginBase):
    InputModel = SimplePluginAInput
    OutputModel = SimplePluginAOutput
    
    async def run(self, inputs: SimplePluginAInput, context: PipelineContext) -> SimplePluginAOutput:
        context["plugin_a_ran"] = True
        context["shared_data"] = "data_from_a"
        await context.save_artifact("a_output.txt", "content from A")
        return SimplePluginAOutput(plugin_a_result="PluginA Succeeded")

class SimplePluginBInput(BaseModel):
    input_from_a: str
    another_param: Optional[str] = "default_b"

class SimplePluginBOutput(BaseModel):
    plugin_b_result: str
    combined_data: str

class SimplePluginB(MockPluginBase):
    InputModel = SimplePluginBInput
    OutputModel = SimplePluginBOutput

    async def run(self, inputs: SimplePluginBInput, context: PipelineContext) -> SimplePluginBOutput:
        context["plugin_b_ran"] = True
        processed_data = f"{inputs.input_from_a} and {inputs.another_param} processed_by_b"
        await context.save_artifact("b_output.txt", processed_data)
        return SimplePluginBOutput(plugin_b_result="PluginB Succeeded", combined_data=processed_data)

# --- Fixtures ---

@pytest.fixture
def mock_artifact_manager(tmp_path):
    return ArtifactManager(base_dir=tmp_path / "artifacts")

@pytest.fixture
def mock_dependency_container_with_services(mock_artifact_manager):
    container = DependencyContainer()
    container.register_instance(ArtifactManager, mock_artifact_manager)
    return container

@pytest.fixture
def mock_step_registry(mock_dependency_container_with_services): # Depends on a container
    registry = StepRegistry(container=mock_dependency_container_with_services)
    # Clear any auto-discovered plugins and register only our mocks for this test
    registry._plugin_info = {} # type: ignore 
    registry.register_plugin("simple_plugin_a", SimplePluginA)
    registry.register_plugin("simple_plugin_b", SimplePluginB)

    print(f"DEBUG: In mock_step_registry fixture (id: {id(registry)}), for simple_plugin_a:")
    plugin_info_a = registry._plugin_info.get("simple_plugin_a") # type: ignore
    if plugin_info_a:
        # Assuming PluginInfo has an output_model attribute
        print(f"  _plugin_info['simple_plugin_a'].output_model: {getattr(plugin_info_a, 'output_model', 'N/A')}")
        print(f"  _plugin_info['simple_plugin_a'].input_model: {getattr(plugin_info_a, 'input_model', 'N/A')}")
    else:
        print(f"  _plugin_info['simple_plugin_a'] not found!")
    print(f"  get_output_model('simple_plugin_a') returns: {registry.get_output_model('simple_plugin_a')}")
    print(f"  get_input_model('simple_plugin_a') returns: {registry.get_input_model('simple_plugin_a')}")

    mock_dependency_container_with_services.register_instance(StepRegistry, registry)
    return registry

@pytest.fixture
def final_mock_dependency_container(mock_dependency_container_with_services, mock_step_registry):
    # This fixture ensures the mock_step_registry (which modifies the container) has run.
    return mock_dependency_container_with_services

@pytest.fixture
def initial_context(mock_artifact_manager):
    ctx = PipelineContext(task_id="test_task_integration", artifact_manager=mock_artifact_manager)
    return ctx

# --- Tests ---

@pytest.mark.asyncio
async def test_simple_linear_pipeline_execution(final_mock_dependency_container, initial_context, mock_step_registry):
    """
    Tests a simple linear pipeline (A -> B) with connections.
    Verifies:
    - Correct execution order.
    - DAGState reflects completion.
    - PluginInputResolver and PluginInvoker work (implicitly by successful execution).
    - Context is updated by plugins.
    - Artifacts are saved.
    """
    print("DEBUG: In test_simple_linear_pipeline_execution, before executeDAG:")
    container_for_executor: DependencyContainer = final_mock_dependency_container
    registry_in_container: StepRegistry = container_for_executor.get_step_registry() # type: ignore
    
    print(f"  ID of mock_step_registry fixture instance: {id(mock_step_registry)}")
    print(f"  ID of registry_in_container from DAGExecutor's perspective: {id(registry_in_container)}")
    print(f"  Is registry_in_container the same as mock_step_registry fixture? {id(registry_in_container) == id(mock_step_registry)}")

    print(f"  For simple_plugin_a in registry_in_container (id: {id(registry_in_container)}):)")
    plugin_info_a_test = registry_in_container._plugin_info.get("simple_plugin_a") # type: ignore
    if plugin_info_a_test:
        print(f"    _plugin_info['simple_plugin_a'].output_model: {getattr(plugin_info_a_test, 'output_model', 'N/A')}")
        print(f"    _plugin_info['simple_plugin_a'].input_model: {getattr(plugin_info_a_test, 'input_model', 'N/A')}")
    else:
        print(f"    _plugin_info['simple_plugin_a'] not found!")
    print(f"    get_output_model('simple_plugin_a') returns: {registry_in_container.get_output_model('simple_plugin_a')}")
    print(f"    get_input_model('simple_plugin_a') returns: {registry_in_container.get_input_model('simple_plugin_a')}")

    executor = DAGExecutor(container=final_mock_dependency_container, use_connections=True)

    pipeline_steps = [
        StepConfig(name="step_a", plugin="simple_plugin_a", depends_on=[]),
        StepConfig(
            name="step_b",
            plugin="simple_plugin_b",
            depends_on=["step_a"],
            connections={
                "inputs": {
                    "input_from_a": "${step_a.plugin_a_result}"
                }
            }
        ),
    ]

    await executor.executeDAG(context=initial_context, steps=pipeline_steps)

    # Assertions for DAGState (via executor._state after execution)
    assert executor._state is not None
    assert executor._state.is_execution_complete()
    assert "step_a" in executor._state.completed_steps
    assert "step_b" in executor._state.completed_steps
    assert not executor._state.failed_steps
    assert executor._state.step_states["step_a"].status == "completed"
    assert executor._state.step_states["step_b"].status == "completed"

    # Assertions for context updates
    assert initial_context["plugin_a_ran"] is True
    assert initial_context["plugin_b_ran"] is True
    assert initial_context["shared_data"] == "data_from_a"
    
    # Check final output of step_b in context
    step_b_output_in_context = initial_context["step_b"]
    assert isinstance(step_b_output_in_context, dict)
    assert step_b_output_in_context["plugin_b_result"] == "PluginB Succeeded"
    assert step_b_output_in_context["combined_data"] == "PluginA Succeeded and default_b processed_by_b"


    # Assertions for artifacts (check if they exist)
    task_artifacts_dir = initial_context.artifacts_dir
    assert (task_artifacts_dir / "a_output.txt").exists()
    assert (task_artifacts_dir / "b_output.txt").exists()
    
    with open(task_artifacts_dir / "a_output.txt", "r") as f:
        assert f.read() == "content from A"
    with open(task_artifacts_dir / "b_output.txt", "r") as f:
        assert f.read() == "PluginA Succeeded and default_b processed_by_b"

    # Verify saved artifacts in context (PluginOutputHandler should place Pydantic model dump)
    step_a_artifacts = executor._state.step_states["step_a"].artifacts
    step_b_artifacts = executor._state.step_states["step_b"].artifacts
    
    assert len(step_a_artifacts) > 0 # at least one artifact
    assert any(a.name == "a_output.txt" for a in step_a_artifacts)
    
    assert len(step_b_artifacts) > 0
    assert any(a.name == "b_output.txt" for a in step_b_artifacts) 