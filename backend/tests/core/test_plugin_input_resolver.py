from typing import Any, Dict, Optional
from unittest.mock import MagicMock

import pytest
from pydantic import BaseModel, Field

from src.core.artifact_manager import ArtifactManager
from src.core.connections import EnhancedContext
from src.core.plugin_input_resolver import PluginInputResolver
from src.core.step_config import StepConfig
from src.plugins.plugin_base import PluginBase


# --- Pydantic Models for Testing ---
class PluginInputBasic(BaseModel):
    text: str
    number: int


class PluginInputWithAlias(BaseModel):
    actual_name: str = Field(alias="alias_name")
    regular_field: int


class PluginInputOptional(BaseModel):
    required_field: str
    optional_field: Optional[str] = None


# --- Test Plugin Classes ---
class BaseTestPlugin(PluginBase):
    """Base test plugin using modern syntax."""

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None,
    ):
        super().__init__(artifact_manager, config, provider_manager)

    async def run(self, context: Any) -> Any:
        """Test run method - not called in these tests."""
        # This is a test plugin that doesn't actually run
        raise NotImplementedError("Test plugin run method should not be called")


class PluginBasic(BaseTestPlugin):
    """Test plugin with basic input model."""

    input = PluginInputBasic
    INPUT_TYPES = {"text", "number"}
    TYPE_DESCRIPTIONS = {"text": "Text input", "number": "Number input"}


class PluginWithAlias(BaseTestPlugin):
    """Test plugin with aliased input model."""

    input = PluginInputWithAlias
    INPUT_TYPES = {"actual_name", "regular_field"}
    TYPE_DESCRIPTIONS = {
        "actual_name": "Actual name field",
        "regular_field": "Regular field",
    }


class PluginOptional(BaseTestPlugin):
    """Test plugin with optional fields."""

    input = PluginInputOptional
    INPUT_TYPES = {"required_field", "optional_field"}
    TYPE_DESCRIPTIONS = {
        "required_field": "Required field",
        "optional_field": "Optional field",
    }


class PluginNoInput(BaseTestPlugin):
    """Test plugin without input model."""


# --- Fixtures ---
@pytest.fixture()
def resolver() -> PluginInputResolver:
    return PluginInputResolver()


@pytest.fixture()
def mock_step_config() -> MagicMock:
    step = MagicMock(spec=StepConfig)
    step.name = "test_step"
    return step


@pytest.fixture()
def mock_artifact_manager(tmp_path) -> ArtifactManager:
    return ArtifactManager(base_dir=tmp_path)


# Helper function to create EnhancedContext
def create_enhanced_context(
    task_id: str,
    artifact_manager: ArtifactManager,
    initial_data: Optional[Dict[str, Any]] = None,
) -> EnhancedContext:
    context = EnhancedContext(task_id, {}, artifact_manager)
    if initial_data:
        for k, v in initial_data.items():
            context[k] = v
    return context


# --- Tests for Plugin Input Resolution ---


@pytest.mark.asyncio()
async def test_plugin_input_from_resolved_kwargs(
    resolver, mock_artifact_manager, mock_step_config
):
    plugin = PluginBasic(artifact_manager=mock_artifact_manager)
    context = create_enhanced_context("task1", mock_artifact_manager)
    mock_resolved_kwargs = {"text": "hello", "number": 123}  # Keys are field names
    context.get_step_input = MagicMock(return_value=mock_resolved_kwargs)

    payload = resolver.resolve_inputs(plugin, mock_step_config, context)

    assert isinstance(payload, PluginInputBasic)
    assert payload.text == "hello"
    assert payload.number == 123
    context.get_step_input.assert_called_once_with(mock_step_config.name)


@pytest.mark.asyncio()
async def test_plugin_input_from_resolved_kwargs_alias(
    resolver, mock_artifact_manager, mock_step_config
):
    plugin = PluginWithAlias(artifact_manager=mock_artifact_manager)
    context = create_enhanced_context("task1", mock_artifact_manager)
    # resolved_kwargs uses the alias
    mock_resolved_kwargs = {"alias_name": "via alias", "regular_field": 456}
    context.get_step_input = MagicMock(return_value=mock_resolved_kwargs)

    payload = resolver.resolve_inputs(plugin, mock_step_config, context)

    assert isinstance(payload, PluginInputWithAlias)
    assert payload.actual_name == "via alias"
    assert payload.regular_field == 456


@pytest.mark.asyncio()
async def test_plugin_input_from_context_fallback(
    resolver, mock_artifact_manager, mock_step_config
):
    plugin = PluginBasic(artifact_manager=mock_artifact_manager)
    # Context data uses field names or aliases (resolver handles which to pick)
    context = create_enhanced_context(
        "task1",
        mock_artifact_manager,
        initial_data={"text": "from context", "number": 789},
    )
    context.get_step_input = MagicMock(return_value={})

    payload = resolver.resolve_inputs(plugin, mock_step_config, context)

    assert isinstance(payload, PluginInputBasic)
    assert payload.text == "from context"
    assert payload.number == 789


@pytest.mark.asyncio()
async def test_plugin_input_kwargs_precedence_over_context(
    resolver, mock_artifact_manager, mock_step_config
):
    plugin = PluginBasic(artifact_manager=mock_artifact_manager)
    context = create_enhanced_context(
        "task1",
        mock_artifact_manager,
        initial_data={"text": "context text", "number": 111},
    )
    mock_resolved_kwargs = {"text": "kwargs text", "number": 222}  # Field names
    context.get_step_input = MagicMock(return_value=mock_resolved_kwargs)

    payload = resolver.resolve_inputs(plugin, mock_step_config, context)

    assert isinstance(payload, PluginInputBasic)
    assert payload.text == "kwargs text"
    assert payload.number == 222


@pytest.mark.asyncio()
async def test_plugin_validation_failure_missing_field(
    resolver, mock_artifact_manager, mock_step_config
):
    plugin = PluginBasic(artifact_manager=mock_artifact_manager)
    context = create_enhanced_context("task1", mock_artifact_manager)
    context.get_step_input = MagicMock(return_value={"text": "only text"})

    payload = resolver.resolve_inputs(plugin, mock_step_config, context)
    assert payload is None


@pytest.mark.asyncio()
async def test_plugin_validation_failure_wrong_type(
    resolver, mock_artifact_manager, mock_step_config
):
    plugin = PluginBasic(artifact_manager=mock_artifact_manager)
    context = create_enhanced_context("task1", mock_artifact_manager)
    context.get_step_input = MagicMock(
        return_value={"text": "hello", "number": "not a number"}
    )

    payload = resolver.resolve_inputs(plugin, mock_step_config, context)
    assert payload is None


@pytest.mark.asyncio()
async def test_plugin_optional_field_not_provided(
    resolver, mock_artifact_manager, mock_step_config
):
    plugin = PluginOptional(artifact_manager=mock_artifact_manager)
    context = create_enhanced_context("task1", mock_artifact_manager)
    context.get_step_input = MagicMock(return_value={"required_field": "req val"})

    payload = resolver.resolve_inputs(plugin, mock_step_config, context)
    assert isinstance(payload, PluginInputOptional)
    assert payload.required_field == "req val"
    assert payload.optional_field is None


@pytest.mark.asyncio()
async def test_plugin_no_input_model_returns_none(
    resolver, mock_artifact_manager, mock_step_config
):
    plugin = PluginNoInput(artifact_manager=mock_artifact_manager)
    context = create_enhanced_context("task1", mock_artifact_manager)
    context.get_step_input = MagicMock(return_value={"some_data": "foo"})

    payload = resolver.resolve_inputs(plugin, mock_step_config, context)
    assert payload is None
