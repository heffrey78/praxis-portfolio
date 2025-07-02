"""Service for working with plugins and extracting plugin metadata."""

import inspect
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Type, TypeVar

from pydantic import BaseModel

from src.core.plugin_discovery import PluginDiscovery
from src.plugins.plugin_base import PluginBase, get_field_description, get_model_fields

logger = logging.getLogger(__name__)

T = TypeVar("T")


@dataclass
class TypeInfo:
    """Information about a plugin input or output type."""

    name: str
    type: str = "string"  # Default to string if type can't be determined
    description: str = ""
    json_schema: Optional[Dict[str, Any]] = (
        None  # JSON schema representation for complex types
    )


@dataclass
class ConfigField:
    """Information about a configuration field for a plugin."""

    name: str
    type: str
    required: bool
    description: str = ""
    default_value: Optional[str] = None


@dataclass
class PluginInfo:
    """Comprehensive information about a plugin."""

    id: str
    name: str
    input_types: List[TypeInfo]
    output_types: List[TypeInfo]
    config_fields: List[ConfigField]
    type: str = ""  # Plugin type based on folder (flow, transform, source, interaction)
    description: str = ""
    version: str = ""


class PluginService:
    """Service for working with plugins and extracting plugin metadata."""

    def __init__(self, plugin_discovery: Optional[PluginDiscovery] = None) -> None:
        """
        Initialize the plugin service.

        Args:
            plugin_discovery: Optional plugin discovery instance. If not provided,
                one will be created using the default plugins directory.
        """
        self._plugin_discovery = plugin_discovery
        if not plugin_discovery:
            # Create a default plugin discovery instance
            plugins_dir = Path(__file__).parent.parent / "plugins"
            self._plugin_discovery = PluginDiscovery(plugins_dir)

        self._plugins_cache: Dict[str, Type[PluginBase]] = {}
        self._plugin_info_cache: Dict[str, PluginInfo] = {}

    def get_all_plugins(self) -> Dict[str, Type[PluginBase]]:
        """
        Get all available plugins.

        Returns:
            Dictionary mapping plugin ID to plugin class
        """
        if not self._plugins_cache and self._plugin_discovery:
            self._plugins_cache = self._plugin_discovery.discover_plugins()
        return self._plugins_cache

    def get_plugin_class(self, plugin_id: str) -> Optional[Type[PluginBase]]:
        """
        Get a plugin class by ID.

        Args:
            plugin_id: The plugin identifier

        Returns:
            The plugin class or None if not found
        """
        plugins = self.get_all_plugins()
        return plugins.get(plugin_id)

    def get_plugin_info(self, plugin_id: str, plugin_class: Any) -> PluginInfo:
        """
        Get detailed information about a plugin with caching.

        Args:
            plugin_id: The plugin identifier
            plugin_class: The plugin class

        Returns:
            PluginInfo containing structured information about the plugin
        """
        cache_key = f"plugin_info_{plugin_id}"
        if cache_key not in self._plugin_info_cache:
            self._plugin_info_cache[cache_key] = self._extract_plugin_info(
                plugin_id, plugin_class
            )
        return self._plugin_info_cache[cache_key]

    def get_all_plugin_info(self) -> List[PluginInfo]:
        """
        Get information about all available plugins.

        Returns:
            List of plugin information objects, sorted by ID
        """
        plugins = self.get_all_plugins()
        result = []
        for plugin_id, plugin_class in plugins.items():
            try:
                plugin_info = self.get_plugin_info(plugin_id, plugin_class)
                result.append(plugin_info)
            except Exception as e:
                logger.error(f"Error extracting info for plugin {plugin_id}: {str(e)}")
        return sorted(result, key=lambda p: p.id)

    def get_plugin_info_by_id(self, plugin_id: str) -> Optional[PluginInfo]:
        """
        Get information about a specific plugin by ID.

        Args:
            plugin_id: The plugin identifier

        Returns:
            PluginInfo or None if the plugin is not found
        """
        plugin_class = self.get_plugin_class(plugin_id)
        if not plugin_class:
            return None

        try:
            return self.get_plugin_info(plugin_id, plugin_class)
        except Exception as e:
            logger.error(f"Error extracting info for plugin {plugin_id}: {str(e)}")
            return None

    def _extract_schema_for_complex_types(
        self, plugin_id: str, plugin_class: Any
    ) -> Dict[str, Dict[str, Any]]:
        """
        Extract JSON schema information for complex types used in the plugin.

        This method attempts to derive JSON schema for input and output types
        by examining models, documentation, and example data.

        Args:
            plugin_id: The plugin identifier
            plugin_class: The plugin class

        Returns:
            Dictionary mapping field names to their JSON schema representations
        """
        schema_map: Dict[str, Any] = {}

        # Try to get schemas from models
        if hasattr(plugin_class, "input") and plugin_class.input:
            input_model = plugin_class.input
            self._extract_schema_from_model(input_model, schema_map)

        if hasattr(plugin_class, "output") and plugin_class.output:
            output_model = plugin_class.output
            self._extract_schema_from_model(output_model, schema_map)

        # Try to get schemas from example JSONs or known types
        if plugin_id == "content_qa":
            # Special case for QA pairs which have a well-known structure
            schema_map["qa_pairs"] = {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "type": {
                            "type": "string",
                            "enum": ["MULTIPLE_CHOICE", "FREE_RESPONSE"],
                        },
                        "question": {"type": "string"},
                        "chapter_title": {"type": "string"},
                        "chapter_start": {"type": "number"},
                        "options": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "answer": {"type": "string"},
                                    "is_correct": {"type": "boolean"},
                                    "explanation": {"type": "string"},
                                },
                            },
                        },
                        "expected_answer": {"type": "string"},
                    },
                },
            }

        # Add more specific schema mappings for common plugin types
        if "chapters" in schema_map:
            schema_map["chapters"] = {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "start": {"type": "number"},
                        "end": {"type": "number"},
                        "content": {"type": "string"},
                    },
                },
            }

        if "segments" in schema_map:
            schema_map["segments"] = {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "start": {"type": "number"},
                        "end": {"type": "number"},
                        "text": {"type": "string"},
                    },
                },
            }

        if "key_points" in schema_map:
            schema_map["key_points"] = {"type": "array", "items": {"type": "string"}}

        if "themes" in schema_map:
            schema_map["themes"] = {"type": "array", "items": {"type": "string"}}

        return schema_map

    def _extract_schema_from_model(
        self, model: Any, schema_map: Dict[str, Dict[str, Any]]
    ) -> None:
        """Extract JSON schema from a Pydantic model."""
        if not model:
            return

        try:
            # Check if model has schema method (Pydantic v1)
            if hasattr(model, "schema"):
                schema = model.schema()
                if "properties" in schema:
                    for field_name, field_schema in schema["properties"].items():
                        schema_map[field_name] = field_schema
            # Check if model has model_json_schema method (Pydantic v2)
            elif hasattr(model, "model_json_schema"):
                schema = model.model_json_schema()
                if "properties" in schema:
                    for field_name, field_schema in schema["properties"].items():
                        schema_map[field_name] = field_schema
        except Exception as e:
            logger.debug(f"Error extracting schema from model: {str(e)}")

    def _extract_plugin_info(self, plugin_id: str, plugin_class: Any) -> PluginInfo:
        """
        Extract plugin information in a consistent format for plugins.

        Args:
            plugin_id: The identifier for the plugin
            plugin_class: The plugin class

        Returns:
            PluginInfo containing structured information about the plugin
        """
        # Basic information
        name = getattr(plugin_class, "NAME", plugin_id)
        description = getattr(plugin_class, "DESCRIPTION", "")
        version = getattr(plugin_class, "VERSION", "")

        # Determine plugin type from module path
        plugin_type = ""
        if hasattr(plugin_class, "__module__"):
            module_path = plugin_class.__module__
            # Parse module path to find plugin type (folder name)
            parts = module_path.split(".")
            # Looking for pattern like src.plugins.transform.xyz or src.plugins.flow.xyz
            if (
                len(parts) > 2
                and parts[0] == "src"
                and parts[1] == "plugins"
                and len(parts) > 3
            ):
                plugin_type = parts[
                    2
                ]  # e.g., "transform", "flow", "source", "interaction"

        # Get schema information for complex types
        schema_map = self._extract_schema_for_complex_types(plugin_id, plugin_class)

        # Extract input types
        input_types = []
        input_model = None  # default
        if getattr(plugin_class, "InputModel", None) is not None:
            input_model = plugin_class.InputModel
        elif getattr(plugin_class, "input", None) is not None:
            input_model = plugin_class.input
        if input_model is not None:
            try:
                # Get field types from model
                field_types = {}
                if hasattr(input_model, "__annotations__"):
                    field_types = input_model.__annotations__
                elif hasattr(input_model, "model_fields"):
                    model_fields = get_model_fields(input_model)
                    for field_name, field in model_fields.items():
                        field_types[field_name] = field.annotation

                if hasattr(input_model, "Config"):
                    input_type_names = getattr(input_model.Config, "input_types", [])
                    input_descriptions = getattr(
                        input_model.Config, "input_descriptions", {}
                    )
                    for type_name in input_type_names:
                        type_schema = schema_map.get(type_name)
                        input_types.append(
                            TypeInfo(
                                name=type_name,
                                type=self._get_type_str(field_types.get(type_name)),
                                description=input_descriptions.get(type_name, ""),
                                json_schema=type_schema,
                            )
                        )
                else:
                    fields = get_model_fields(input_model)
                    for field_name, field in fields.items():
                        description = get_field_description(field) or ""
                        field_type = self._get_type_str(field_types.get(field_name))
                        type_schema = schema_map.get(field_name)
                        input_types.append(
                            TypeInfo(
                                name=field_name,
                                type=field_type,
                                description=description,
                                json_schema=type_schema,
                            )
                        )
            except Exception as e:
                logger.warning(
                    f"Error extracting input types for plugin {plugin_id}: {str(e)}"
                )

        # Extract output types
        output_types = []
        output_model = None
        if getattr(plugin_class, "OutputModel", None) is not None:
            output_model = plugin_class.OutputModel
        elif getattr(plugin_class, "output", None) is not None:
            output_model = plugin_class.output
        if output_model is not None:
            try:
                # Get field types from model
                field_types = {}
                if hasattr(output_model, "__annotations__"):
                    field_types = output_model.__annotations__
                elif hasattr(output_model, "model_fields"):
                    model_fields = get_model_fields(output_model)
                    for field_name, field in model_fields.items():
                        field_types[field_name] = field.annotation

                if hasattr(output_model, "Config"):
                    output_type_names = getattr(output_model.Config, "output_types", [])
                    output_descriptions = getattr(
                        output_model.Config, "output_descriptions", {}
                    )
                    for type_name in output_type_names:
                        type_schema = schema_map.get(type_name)
                        output_types.append(
                            TypeInfo(
                                name=type_name,
                                type=self._get_type_str(field_types.get(type_name)),
                                description=output_descriptions.get(type_name, ""),
                                json_schema=type_schema,
                            )
                        )
                else:
                    fields = get_model_fields(output_model)
                    for field_name, field in fields.items():
                        description = get_field_description(field) or ""
                        field_type = self._get_type_str(field_types.get(field_name))
                        type_schema = schema_map.get(field_name)
                        output_types.append(
                            TypeInfo(
                                name=field_name,
                                type=field_type,
                                description=description,
                                json_schema=type_schema,
                            )
                        )
            except Exception as e:
                logger.warning(
                    f"Error extracting output types for plugin {plugin_id}: {str(e)}"
                )

        # Extract config fields
        config_fields = []
        config_model_cls: Optional[Type[BaseModel]] = None

        # Try to find the Pydantic config model class using common conventions
        if (
            hasattr(plugin_class, "Config")
            and inspect.isclass(plugin_class.Config)
            and issubclass(plugin_class.Config, BaseModel)
        ):
            config_model_cls = plugin_class.Config
            logger.debug(
                f"Plugin {plugin_id}: Found config model via 'Config' inner class."
            )
        elif (
            hasattr(plugin_class, "config_model_class")
            and inspect.isclass(plugin_class.config_model_class)
            and issubclass(plugin_class.config_model_class, BaseModel)
        ):
            config_model_cls = plugin_class.config_model_class
            logger.debug(
                f"Plugin {plugin_id}: Found config model via 'config_model_class' attribute."
            )
        elif (
            hasattr(plugin_class, "ConfigModel")
            and inspect.isclass(plugin_class.ConfigModel)
            and issubclass(plugin_class.ConfigModel, BaseModel)
        ):  # As used by PluginBase
            config_model_cls = plugin_class.ConfigModel
            logger.debug(
                f"Plugin {plugin_id}: Found config model via 'ConfigModel' attribute."
            )
        elif (
            hasattr(plugin_class, "config")
            and inspect.isclass(plugin_class.config)
            and issubclass(plugin_class.config, BaseModel)
        ):  # Original check
            config_model_cls = plugin_class.config
            logger.debug(
                f"Plugin {plugin_id}: Found config model via 'config' attribute."
            )

        if config_model_cls:
            try:
                # Logic for Pydantic v1 style models (iterating __fields__)
                if hasattr(config_model_cls, "__fields__"):
                    logger.debug(
                        f"Plugin {plugin_id}: Introspecting config model {config_model_cls.__name__} using __fields__ (expected pydantic.fields.FieldInfo values)."
                    )
                    for (
                        field_name,
                        field_info_object,
                    ) in config_model_cls.model_fields.items():
                        raw_annotation = getattr(field_info_object, "annotation", Any)
                        field_type_str = self._get_type_str(raw_annotation)

                        description_str = getattr(
                            field_info_object, "description", None
                        )
                        if description_str is None:
                            description_str = ""

                        actual_field_default = getattr(
                            field_info_object, "default", object()
                        )
                        field_default_factory = getattr(
                            field_info_object, "default_factory", None
                        )

                        is_undefined_sentinel = (
                            type(actual_field_default).__name__ == "UndefinedType"
                            or type(actual_field_default).__name__
                            == "PydanticUndefinedType"
                        )
                        is_field_required = is_undefined_sentinel and (
                            field_default_factory is None
                        )

                        default_val_str = None
                        if not is_field_required:
                            if field_default_factory is not None:
                                pass
                            elif (
                                not is_undefined_sentinel
                                and actual_field_default is not None
                            ):
                                default_val_str = str(actual_field_default)

                        config_fields.append(
                            ConfigField(
                                name=field_name,
                                type=field_type_str,
                                required=is_field_required,
                                description=description_str,
                                default_value=default_val_str,
                            )
                        )
                # Logic for Pydantic v2 style models (iterating model_fields)
                elif hasattr(config_model_cls, "model_fields"):
                    logger.debug(
                        f"Plugin {plugin_id}: Introspecting config model {config_model_cls.__name__} using model_fields (Pydantic v2 style)."
                    )
                    model_fields = get_model_fields(config_model_cls)
                    for field_name, field in model_fields.items():
                        field_type_str = self._get_type_str(field.annotation)
                        description_str = getattr(field, "description", None)
                        if description_str is None:
                            description_str = ""

                        is_req = field.is_required()

                        default_val_str = None
                        if not is_req:
                            actual_default = field.get_default(
                                call_default_factory=True
                            )
                            if actual_default is not None:
                                default_val_str = str(actual_default)

                        config_fields.append(
                            ConfigField(
                                name=field_name,
                                type=field_type_str,
                                required=is_req,
                                description=description_str,
                                default_value=default_val_str,
                            )
                        )
                else:
                    logger.warning(
                        f"Plugin {plugin_id}: Config model {config_model_cls.__name__} identified but no Pydantic fields found (__fields__ or model_fields)."
                    )
            except Exception as e:
                logger.warning(
                    f"Error extracting config fields for plugin {plugin_id} from {config_model_cls.__name__}: {str(e)}",
                    exc_info=True,
                )
        else:
            logger.debug(
                f"Plugin {plugin_id}: No Pydantic config model class found. Config fields will be empty."
            )

        return PluginInfo(
            id=plugin_id,
            name=name,
            input_types=input_types,
            output_types=output_types,
            config_fields=config_fields,
            type=plugin_type,
            description=description,
            version=version,
        )

    def _get_type_str(self, type_annotation: Any) -> str:
        """Convert a type annotation to a simple string representation.

        This method simplifies complex type annotations to make them more
        user-friendly for UI display purposes.

        Args:
            type_annotation: The type annotation from Pydantic model

        Returns:
            A simplified string representation of the type
        """
        if type_annotation is None:
            return "string"

        type_str = str(type_annotation)

        # Clean up class representation format
        if type_str.startswith("<class '") and type_str.endswith("'>"):
            # Extract the actual type name from class representation
            inner_type = type_str[8:-2]  # Remove "<class '" and "'>"
            if inner_type == "str":
                return "string"
            if inner_type == "int":
                return "integer"
            if inner_type == "float":
                return "number"
            if inner_type == "bool":
                return "boolean"
            if inner_type in ("list", "List"):
                return "array"
            if inner_type in ("dict", "Dict"):
                return "object"
            # Return simplified type without class representation
            return inner_type

        # Handle Union types (e.g., Union[str, Path] -> string)
        if "Union[" in type_str:
            # Extract first type from Union as the primary type
            inner = type_str[type_str.find("[") + 1 : type_str.rfind("]")]
            types = [t.strip() for t in inner.split(",")]
            first_type = types[0]

            # Handle common type aliases
            if "str" in first_type or "Path" in first_type:
                return "string"
            if "int" in first_type:
                return "integer"
            if "float" in first_type:
                return "number"
            if "bool" in first_type:
                return "boolean"
            if "List" in first_type or "list" in first_type:
                return "array"
            if "Dict" in first_type or "dict" in first_type:
                return "object"
            return first_type

        # Handle basic Python types
        if type_str == "str":
            return "string"
        if type_str == "int":
            return "integer"
        if type_str == "float":
            return "number"
        if type_str == "bool":
            return "boolean"
        if "List" in type_str or "list" in type_str:
            return "array"
        if "Dict" in type_str or "dict" in type_str:
            return "object"
        if "Optional" in type_str:
            # Extract the inner type from Optional
            inner = type_str[type_str.find("[") + 1 : type_str.rfind("]")]
            return self._get_type_str(inner)

        # Return the type string as-is for unknown types
        return type_str

    def clear_cache(self) -> None:
        """Clear the plugin and plugin info caches."""
        self._plugins_cache.clear()
        self._plugin_info_cache.clear()
