import pytest
from typing import Dict, Any, Optional, Union, Type, List, Set, ClassVar
from unittest.mock import MagicMock

from pydantic import BaseModel, Field

from src.core.plugin_input_resolver import PluginInputResolver
from src.plugins.plugin_base import PluginBase, get_model_fields, PYDANTIC_AVAILABLE
from src.core.connections import EnhancedContext
from src.core.step_config import StepConfig
from src.core.artifact_manager import ArtifactManager

# --- Pydantic Models for Testing ---
class ModernPluginInputBasic(BaseModel):
    text: str
    number: int

class ModernPluginInputWithAlias(BaseModel):
    actual_name: str = Field(alias="alias_name")
    regular_field: int

class ModernPluginInputOptional(BaseModel):
    required_field: str
    optional_field: Optional[str] = None

# --- Base Mock Plugin Class ---
class BaseTestPlugin(PluginBase):
    requirements: List[str]  # Instance variable
    _is_modern_override: Optional[bool] = None

    InputModel: ClassVar[Optional[Type[BaseModel]]] = None
    input: ClassVar[Optional[Type[BaseModel]]] = None
    OUTPUT_TYPES: ClassVar[Set[str]] = set()
    TYPE_DESCRIPTIONS: ClassVar[Dict[str, str]] = {} # Base, to be overridden by dynamic classes

    def __init__(self,
                 artifact_manager: Optional[ArtifactManager] = None,
                 config: Optional[Dict[str, Any]] = None,
                 requirements_override: Optional[List[str]] = None,
                 is_modern_override: Optional[bool] = None):

        self.requirements = requirements_override if requirements_override is not None else []
        self._is_modern_override = is_modern_override
        # TYPE_DESCRIPTIONS should be set on the dynamic subclass *before* this init is called.
        super().__init__(artifact_manager, config)

    async def run(self, context):
        pass # Not called in these tests

    def _is_modern_pydantic_plugin(self) -> bool:
        if self._is_modern_override is not None:
            return self._is_modern_override
        
        cls = self.__class__
        if PYDANTIC_AVAILABLE:
            from pydantic import BaseModel as PydanticBaseModel_local # type: ignore
            input_model_attr = getattr(cls, 'InputModel', None) or getattr(cls, 'input', None)
            if input_model_attr and isinstance(input_model_attr, type) and issubclass(input_model_attr, PydanticBaseModel_local):
                return True
        return False

# --- Fixtures ---
@pytest.fixture
def resolver() -> PluginInputResolver:
    return PluginInputResolver()

@pytest.fixture
def mock_step_config() -> MagicMock:
    step = MagicMock(spec=StepConfig)
    step.name = "test_step"
    return step

@pytest.fixture
def mock_artifact_manager(tmp_path) -> ArtifactManager:
    return ArtifactManager(base_dir=tmp_path)

# Helper function to create EnhancedContext
def create_enhanced_context(
    task_id: str,
    artifact_manager: ArtifactManager,
    initial_data: Optional[Dict[str, Any]] = None
) -> EnhancedContext:
    context = EnhancedContext(task_id, {}, artifact_manager)
    if initial_data:
        for k, v in initial_data.items():
            context[k] = v
    return context

# --- Tests for Modern Pydantic Plugins ---

@pytest.mark.asyncio
async def test_modern_plugin_input_from_resolved_kwargs(resolver, mock_artifact_manager, mock_step_config):
    class TestPlugin(BaseTestPlugin):
        InputModel = ModernPluginInputBasic
        TYPE_DESCRIPTIONS = {"text": "d", "number": "d"} # Field names

    plugin = TestPlugin(artifact_manager=mock_artifact_manager, is_modern_override=True)
    context = create_enhanced_context("task1", mock_artifact_manager)
    mock_resolved_kwargs = {"text": "hello", "number": 123} # Keys are field names
    context.get_step_input = MagicMock(return_value=mock_resolved_kwargs)
    
    payload = resolver.resolve_inputs(plugin, mock_step_config, context)

    assert isinstance(payload, ModernPluginInputBasic)
    assert payload.text == "hello"
    assert payload.number == 123
    context.get_step_input.assert_called_once_with(mock_step_config.name)

@pytest.mark.asyncio
async def test_modern_plugin_input_from_resolved_kwargs_alias(resolver, mock_artifact_manager, mock_step_config):
    class TestPlugin(BaseTestPlugin):
        InputModel = ModernPluginInputWithAlias
        # TYPE_DESCRIPTIONS uses actual field names as keys
        TYPE_DESCRIPTIONS = {"actual_name": "d", "regular_field": "d"} 

    plugin = TestPlugin(artifact_manager=mock_artifact_manager, is_modern_override=True)
    context = create_enhanced_context("task1", mock_artifact_manager)
    # resolved_kwargs uses the alias
    mock_resolved_kwargs = {"alias_name": "via alias", "regular_field": 456}
    context.get_step_input = MagicMock(return_value=mock_resolved_kwargs)

    payload = resolver.resolve_inputs(plugin, mock_step_config, context)

    assert isinstance(payload, ModernPluginInputWithAlias)
    assert payload.actual_name == "via alias"
    assert payload.regular_field == 456

@pytest.mark.asyncio
async def test_modern_plugin_input_from_context_fallback(resolver, mock_artifact_manager, mock_step_config):
    class TestPlugin(BaseTestPlugin):
        InputModel = ModernPluginInputBasic
        TYPE_DESCRIPTIONS = {"text": "d", "number": "d"}

    plugin = TestPlugin(artifact_manager=mock_artifact_manager, is_modern_override=True)
    # Context data uses field names or aliases (resolver handles which to pick)
    context = create_enhanced_context("task1", mock_artifact_manager, initial_data={"text": "from context", "number": 789})
    context.get_step_input = MagicMock(return_value={}) 

    payload = resolver.resolve_inputs(plugin, mock_step_config, context)

    assert isinstance(payload, ModernPluginInputBasic)
    assert payload.text == "from context"
    assert payload.number == 789

@pytest.mark.asyncio
async def test_modern_plugin_input_kwargs_precedence_over_context(resolver, mock_artifact_manager, mock_step_config):
    class TestPlugin(BaseTestPlugin):
        InputModel = ModernPluginInputBasic
        TYPE_DESCRIPTIONS = {"text": "d", "number": "d"}

    plugin = TestPlugin(artifact_manager=mock_artifact_manager, is_modern_override=True)
    context = create_enhanced_context("task1", mock_artifact_manager, initial_data={"text": "context text", "number": 111})
    mock_resolved_kwargs = {"text": "kwargs text", "number": 222} # Field names
    context.get_step_input = MagicMock(return_value=mock_resolved_kwargs)

    payload = resolver.resolve_inputs(plugin, mock_step_config, context)

    assert isinstance(payload, ModernPluginInputBasic)
    assert payload.text == "kwargs text" 
    assert payload.number == 222

@pytest.mark.asyncio
async def test_modern_plugin_validation_failure_missing_field(resolver, mock_artifact_manager, mock_step_config):
    class TestPlugin(BaseTestPlugin):
        InputModel = ModernPluginInputBasic
        TYPE_DESCRIPTIONS = {"text": "d", "number": "d"}

    plugin = TestPlugin(artifact_manager=mock_artifact_manager, is_modern_override=True)
    context = create_enhanced_context("task1", mock_artifact_manager)
    context.get_step_input = MagicMock(return_value={"text": "only text"}) 

    payload = resolver.resolve_inputs(plugin, mock_step_config, context)
    assert payload is None

@pytest.mark.asyncio
async def test_modern_plugin_validation_failure_wrong_type(resolver, mock_artifact_manager, mock_step_config):
    class TestPlugin(BaseTestPlugin):
        InputModel = ModernPluginInputBasic
        TYPE_DESCRIPTIONS = {"text": "d", "number": "d"}

    plugin = TestPlugin(artifact_manager=mock_artifact_manager, is_modern_override=True)
    context = create_enhanced_context("task1", mock_artifact_manager)
    context.get_step_input = MagicMock(return_value={"text": "hello", "number": "not a number"})
    
    payload = resolver.resolve_inputs(plugin, mock_step_config, context)
    assert payload is None

@pytest.mark.asyncio
async def test_modern_plugin_optional_field_not_provided(resolver, mock_artifact_manager, mock_step_config):
    class TestPlugin(BaseTestPlugin):
        InputModel = ModernPluginInputOptional

    plugin = TestPlugin(artifact_manager=mock_artifact_manager, is_modern_override=True)
    context = create_enhanced_context("task1", mock_artifact_manager)
    context.get_step_input = MagicMock(return_value={"required_field": "req val"})

    payload = resolver.resolve_inputs(plugin, mock_step_config, context)
    assert isinstance(payload, ModernPluginInputOptional)
    assert payload.required_field == "req val"
    assert payload.optional_field is None

@pytest.mark.asyncio
async def test_modern_plugin_no_input_model_returns_none(resolver, mock_artifact_manager, mock_step_config):
    class TestPlugin(BaseTestPlugin):
        # InputModel is deliberately not set (remains None from BaseTestPlugin)
        pass

    plugin = TestPlugin(artifact_manager=mock_artifact_manager, is_modern_override=True)
    context = create_enhanced_context("task1", mock_artifact_manager)
    context.get_step_input = MagicMock(return_value={"some_data": "foo"})

    payload = resolver.resolve_inputs(plugin, mock_step_config, context)
    assert payload is None

# --- Tests for Legacy Plugins ---

@pytest.mark.asyncio
async def test_legacy_plugin_input_from_resolved_kwargs(resolver, mock_artifact_manager, mock_step_config):
    plugin = BaseTestPlugin(
        artifact_manager=mock_artifact_manager,
        is_modern_override=False,
        requirements_override=["legacy_text", "legacy_number"]
    )
    context = create_enhanced_context("task1", mock_artifact_manager)
    mock_resolved_kwargs = {"legacy_text": "hello legacy", "legacy_number": 123}
    context.get_step_input = MagicMock(return_value=mock_resolved_kwargs)

    payload = resolver.resolve_inputs(plugin, mock_step_config, context)
    assert isinstance(payload, dict)
    assert payload == {"legacy_text": "hello legacy", "legacy_number": 123}

@pytest.mark.asyncio
async def test_legacy_plugin_input_from_context_requirements(resolver, mock_artifact_manager, mock_step_config):
    plugin = BaseTestPlugin(
        artifact_manager=mock_artifact_manager,
        is_modern_override=False,
        requirements_override=["req1", "req2"]
    )
    context = create_enhanced_context("task1", mock_artifact_manager, initial_data={"req1": "val1", "req2": "val2", "extra": "ex_val"})
    context.get_step_input = MagicMock(return_value={}) # No resolved kwargs

    payload = resolver.resolve_inputs(plugin, mock_step_config, context)
    assert isinstance(payload, dict)
    assert payload == {"req1": "val1", "req2": "val2"} # Only requirements pulled

@pytest.mark.asyncio
async def test_legacy_plugin_kwargs_precedence_over_context_reqs(resolver, mock_artifact_manager, mock_step_config):
    plugin = BaseTestPlugin(
        artifact_manager=mock_artifact_manager,
        is_modern_override=False,
        requirements_override=["field_a"]
    )
    context = create_enhanced_context("task1", mock_artifact_manager, initial_data={"field_a": "context_val_a"})
    mock_resolved_kwargs = {"field_a": "kwargs_val_a"}
    context.get_step_input = MagicMock(return_value=mock_resolved_kwargs)

    payload = resolver.resolve_inputs(plugin, mock_step_config, context)
    assert isinstance(payload, dict)
    assert payload == {"field_a": "kwargs_val_a"}

@pytest.mark.asyncio
async def test_legacy_plugin_empty_if_no_kwargs_no_matching_reqs(resolver, mock_artifact_manager, mock_step_config):
    plugin = BaseTestPlugin(
        artifact_manager=mock_artifact_manager,
        is_modern_override=False,
        requirements_override=["needed_field"]
    )
    context = create_enhanced_context("task1", mock_artifact_manager, initial_data={"other_field": "other_val"})
    context.get_step_input = MagicMock(return_value={})

    payload = resolver.resolve_inputs(plugin, mock_step_config, context)
    assert isinstance(payload, dict)
    assert payload == {}

@pytest.mark.asyncio
async def test_legacy_plugin_no_kwargs_no_requirements(resolver, mock_artifact_manager, mock_step_config):
    plugin = BaseTestPlugin(
        artifact_manager=mock_artifact_manager,
        is_modern_override=False,
        requirements_override=[] # No requirements
    )
    context = create_enhanced_context("task1", mock_artifact_manager, initial_data={"some_data": "val"})
    context.get_step_input = MagicMock(return_value={})

    payload = resolver.resolve_inputs(plugin, mock_step_config, context)
    assert isinstance(payload, dict)
    assert payload == {} 