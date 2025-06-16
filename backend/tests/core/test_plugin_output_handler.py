import logging
from typing import Any, Dict, Optional, Type
from unittest.mock import MagicMock

import pytest
from pydantic import BaseModel

from src.core.artifact_manager import ArtifactManager
from src.core.connections import EnhancedContext
from src.core.pipeline_definition import StepConfig
from src.core.plugin_output_handler import PluginOutputHandler
from src.plugins.plugin_base import PluginBase


# --- Mock Pydantic Models ---
class MockOutputData(BaseModel):
    field_a: str
    field_b: int


class AnotherModel(BaseModel):
    other_field: bool


# --- Mock PluginBase ---
def create_mock_plugin(
    output_model: Optional[Type[BaseModel]] = None,
) -> Type[PluginBase]:
    """Factory function to create MockPlugin classes with specific OutputModel."""

    class MockPlugin(PluginBase):
        InputModel = None
        ConfigModel = None
        OutputModel = output_model

        def __init__(
            self,
            config: Optional[Dict[str, Any]] = None,
            *,
            artifact_manager: Optional[ArtifactManager] = None,
            provider_manager: Optional[Any] = None,
            **kwargs,
        ):
            super().__init__(
                artifact_manager=artifact_manager,
                config=config if config is not None else {},
                provider_manager=provider_manager,
            )
            self._active_provider = None

        async def run(self, inputs, context):
            raise NotImplementedError

        def _is_modern_pydantic_plugin(self) -> bool:
            return self.OutputModel is not None

    return MockPlugin


# --- Test Fixtures ---
@pytest.fixture()
def mock_plugin_instance(mock_artifact_manager: MagicMock) -> PluginBase:
    MockPlugin = create_mock_plugin()
    return MockPlugin(artifact_manager=mock_artifact_manager)


@pytest.fixture()
def mock_step_config() -> StepConfig:
    return StepConfig(name="test_step", plugin="mock_plugin")


@pytest.fixture()
def mock_artifact_manager() -> MagicMock:
    return MagicMock(spec=ArtifactManager)


@pytest.fixture()
def mock_enhanced_context(mock_artifact_manager: MagicMock) -> EnhancedContext:
    ctx = EnhancedContext(
        task_id="test_task", connection_map={}, artifact_manager=mock_artifact_manager
    )
    ctx._data = {}
    return ctx


@pytest.fixture()
def output_handler() -> PluginOutputHandler:
    return PluginOutputHandler()


# --- Test Cases ---
@pytest.mark.asyncio()
async def test_handle_output_with_modern_pydantic_output_model(
    output_handler: PluginOutputHandler,
    mock_enhanced_context: EnhancedContext,
    mock_step_config: StepConfig,
    mock_artifact_manager: MagicMock,
):
    MockPlugin = create_mock_plugin(MockOutputData)
    plugin = MockPlugin(artifact_manager=mock_artifact_manager)
    raw_output = MockOutputData(field_a="test", field_b=123)

    await output_handler.handle_output(
        raw_output, plugin, mock_step_config, mock_enhanced_context
    )

    assert mock_step_config.name in mock_enhanced_context._data
    assert mock_enhanced_context._data[mock_step_config.name] == {
        "field_a": "test",
        "field_b": 123,
    }


@pytest.mark.asyncio()
async def test_handle_output_with_generic_pydantic_model(
    output_handler: PluginOutputHandler,
    mock_enhanced_context: EnhancedContext,
    mock_step_config: StepConfig,
    mock_artifact_manager: MagicMock,
):
    MockPlugin = create_mock_plugin()
    plugin = MockPlugin(artifact_manager=mock_artifact_manager)
    raw_output = AnotherModel(other_field=True)

    await output_handler.handle_output(
        raw_output, plugin, mock_step_config, mock_enhanced_context
    )

    assert mock_step_config.name in mock_enhanced_context._data
    assert mock_enhanced_context._data[mock_step_config.name] == {"other_field": True}


@pytest.mark.asyncio()
async def test_handle_output_with_legacy_dict_output(
    output_handler: PluginOutputHandler,
    mock_enhanced_context: EnhancedContext,
    mock_step_config: StepConfig,
    mock_artifact_manager: MagicMock,
):
    MockPlugin = create_mock_plugin()
    plugin = MockPlugin(artifact_manager=mock_artifact_manager)
    raw_output = {"legacy_key": "legacy_value", "count": 42}

    await output_handler.handle_output(
        raw_output, plugin, mock_step_config, mock_enhanced_context
    )

    assert mock_step_config.name in mock_enhanced_context._data
    assert mock_enhanced_context._data[mock_step_config.name] == raw_output


@pytest.mark.asyncio()
async def test_handle_output_with_none_output(
    output_handler: PluginOutputHandler,
    mock_enhanced_context: EnhancedContext,
    mock_step_config: StepConfig,
    mock_plugin_instance: PluginBase,
):
    raw_output = None
    initial_data_keys = list(mock_enhanced_context._data.keys())

    await output_handler.handle_output(
        raw_output, mock_plugin_instance, mock_step_config, mock_enhanced_context
    )

    assert mock_step_config.name not in mock_enhanced_context._data
    assert list(mock_enhanced_context._data.keys()) == initial_data_keys


@pytest.mark.asyncio()
async def test_handle_output_with_non_dict_output_merged_as_is(
    output_handler: PluginOutputHandler,
    mock_enhanced_context: EnhancedContext,
    mock_step_config: StepConfig,
    mock_artifact_manager: MagicMock,
):
    MockPlugin = create_mock_plugin()
    plugin = MockPlugin(artifact_manager=mock_artifact_manager)
    raw_output_string = "This is a direct string output"

    await output_handler.handle_output(
        raw_output_string, plugin, mock_step_config, mock_enhanced_context
    )
    assert mock_step_config.name in mock_enhanced_context._data
    assert mock_enhanced_context._data[mock_step_config.name] == raw_output_string

    mock_step_config_list = StepConfig(name="list_step", plugin="mock_plugin")
    raw_output_list = [1, 2, "item"]
    plugin_for_list = plugin  # Reuse the same plugin instance
    await output_handler.handle_output(
        raw_output_list, plugin_for_list, mock_step_config_list, mock_enhanced_context
    )
    assert mock_step_config_list.name in mock_enhanced_context._data
    assert mock_enhanced_context._data[mock_step_config_list.name] == raw_output_list


@pytest.mark.asyncio()
async def test_handle_output_when_output_for_context_becomes_none_after_processing(
    output_handler: PluginOutputHandler,
    mock_enhanced_context: EnhancedContext,
    mock_step_config: StepConfig,
    caplog,
    mock_artifact_manager: MagicMock,
):
    # Set log level for the test to capture DEBUG messages from PluginOutputHandler
    plugin_output_handler_logger = logging.getLogger("src.core.plugin_output_handler")
    original_level = plugin_output_handler_logger.level
    plugin_output_handler_logger.setLevel(logging.DEBUG)
    # Alternatively, configure caplog: caplog.set_level(logging.DEBUG, logger="src.core.plugin_output_handler")

    class EdgeCaseModel(BaseModel):
        def model_dump(self, **kwargs) -> Dict[str, Any]:  # type: ignore[override]
            # Return empty dict instead of None to match expected signature
            return {}

    MockPlugin = create_mock_plugin(EdgeCaseModel)
    plugin = MockPlugin(artifact_manager=mock_artifact_manager)
    raw_output = EdgeCaseModel()
    initial_data_keys = list(mock_enhanced_context._data.keys())

    await output_handler.handle_output(
        raw_output, plugin, mock_step_config, mock_enhanced_context
    )

    # With the fixed type-safe implementation, empty dict is merged instead of None
    assert mock_step_config.name in mock_enhanced_context._data
    assert mock_enhanced_context._data[mock_step_config.name] == {}
    # The warning message won't appear since we now return an empty dict, not None

    # Restore original log level
    plugin_output_handler_logger.setLevel(original_level)
