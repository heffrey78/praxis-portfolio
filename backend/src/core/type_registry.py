import logging
from typing import Any, Dict, List, Optional, Set, Type

from pydantic import BaseModel

from src.plugins.plugin_base import get_model_fields, get_schema_extra

logger = logging.getLogger(__name__)


class TypeRegistry:
    """Registry for semantic type mappings between context field names.

    This registry handles mappings between different field names that represent
    the same semantic data type, allowing plugins to connect automatically without
    requiring exact field name matches.
    """

    def __init__(self) -> None:
        # Map semantic types to the field names that implement them
        self._type_mappings: Dict[str, Set[str]] = {
            "text_content": {"text", "transcript", "content", "timestamped_transcript"},
            "media": {"image_path", "file_path"},
            "segments": {"segments", "chunks"},
        }

        # Reverse mapping for quick lookup
        self._field_to_semantic: Dict[str, str] = {}
        for semantic_type, fields in self._type_mappings.items():
            for field in fields:
                self._field_to_semantic[field] = semantic_type

        # Map model classes to semantic types
        self._model_to_semantic: Dict[Type[BaseModel], str] = {}

        # Map field names to model fields
        self._field_to_model_field: Dict[str, Dict[Type[BaseModel], str]] = {}

    def register_model_class(self, model_class: Type[BaseModel]) -> None:
        """Register a model class and automatically detect its semantic types."""
        model_class_schema_extra = get_schema_extra(model_class)  # Get this once
        model_class_semantic_type = model_class_schema_extra.get(
            "semantic_type"
        ) or self._infer_model_semantic_type(model_class)

        self._model_to_semantic[model_class] = model_class_semantic_type
        logger.debug(
            f"Registered model {model_class.__name__} with overall semantic_type: '{model_class_semantic_type}'"
        )

        fields_dict = get_model_fields(model_class)
        processed_field_semantics: Dict[
            str, str
        ] = {}  # Track assigned semantic type for each field of this model

        # First pass: determine primary semantic type for each field
        for field_name, field_info in fields_dict.items():
            field_own_semantic_type: Optional[str] = None
            # Pydantic v2 uses field.json_schema_extra, v1 uses field.field_info.extra
            field_schema_extra_dict: Optional[Dict[str, Any]] = None
            if hasattr(field_info, "json_schema_extra") and isinstance(
                field_info.json_schema_extra, dict
            ):
                field_schema_extra_dict = dict(field_info.json_schema_extra)
            elif (
                hasattr(field_info, "field_info")
                and hasattr(field_info.field_info, "extra")
                and isinstance(field_info.field_info.extra, dict)
            ):
                field_schema_extra_dict = dict(field_info.field_info.extra)

            if field_schema_extra_dict:
                field_own_semantic_type = field_schema_extra_dict.get("semantic_type")

            determined_semantic_type_for_field: Optional[str] = None  # Default

            if field_own_semantic_type:
                determined_semantic_type_for_field = field_own_semantic_type
                logger.debug(
                    f"Field '{field_name}' in '{model_class.__name__}' has own semantic_type: '{field_own_semantic_type}'"
                )
            elif model_class_semantic_type and model_class_semantic_type != "unknown":
                # Field inherits from its model if model's type is known and field has no explicit type.
                determined_semantic_type_for_field = model_class_semantic_type
                logger.debug(
                    f"Field '{field_name}' in '{model_class.__name__}' inheriting model's semantic_type: '{model_class_semantic_type}'"
                )
            elif field_name in self._field_to_semantic:
                # Field has no explicit type, model type is unknown/None. Fallback to global mapping for field_name.
                determined_semantic_type_for_field = self._field_to_semantic[field_name]
                logger.debug(
                    f"Field '{field_name}' in '{model_class.__name__}' (model type unknown/None or field did not inherit) matched global _field_to_semantic: '{determined_semantic_type_for_field}'"
                )
            elif field_name in self._type_mappings:
                # Field has no explicit, model type is unknown/None, not in global _field_to_semantic,
                # but its name IS a defined semantic type (e.g. a field named "text").
                determined_semantic_type_for_field = field_name
                logger.debug(
                    f"Field '{field_name}' in '{model_class.__name__}' (no other type found) is itself a semantic_type name. Assigning: '{field_name}'"
                )
            else:
                logger.debug(
                    f"Field '{field_name}' in '{model_class.__name__}' could not be assigned a semantic type by deduction. Left unassigned."
                )

            if determined_semantic_type_for_field:
                if determined_semantic_type_for_field not in self._type_mappings:
                    self._type_mappings[determined_semantic_type_for_field] = set()
                self._type_mappings[determined_semantic_type_for_field].add(field_name)
                self._field_to_semantic[field_name] = determined_semantic_type_for_field
                processed_field_semantics[field_name] = (
                    determined_semantic_type_for_field
                )

        # Second pass for compatible_with, after all fields' primary semantic types are established (or not)
        model_level_compatible_with = model_class_schema_extra.get(
            "compatible_with", []
        )
        for field_name, field_info in fields_dict.items():
            # Get field extra dict for compatibility checks (use different variable name)
            field_extra_dict_compat: Optional[Dict[str, Any]] = None

            if hasattr(field_info, "json_schema_extra") and isinstance(
                field_info.json_schema_extra, dict
            ):
                field_extra_dict_compat = dict(field_info.json_schema_extra)
            elif (
                hasattr(field_info, "field_info")
                and hasattr(field_info.field_info, "extra")
                and isinstance(field_info.field_info.extra, dict)
            ):
                field_extra_dict_compat = dict(field_info.field_info.extra)

            compatible_fields_for_this_field: List[str] = (
                field_extra_dict_compat.get("compatible_with", [])
                if field_extra_dict_compat
                else []
            )
            # Model-level compatible_with applies to all its fields IF that field doesn't specify its own semantic type or compatibles already.
            # This needs careful thought. For now, assume model_level_compatible_with means these fields can fulfill the model's role.
            # Let's restrict model_level_compatible_with to apply to the model's main semantic type.
            # This part of logic for compatible_with might need more refinement based on use cases.

            # The semantic type to associate these compatibles with should be the field's own determined semantic type.
            semantic_type_to_propagate = processed_field_semantics.get(field_name)

            if semantic_type_to_propagate and compatible_fields_for_this_field:
                logger.debug(
                    f"Field '{field_name}' (type: {semantic_type_to_propagate}) declares compatible_with: {compatible_fields_for_this_field}"
                )
                if semantic_type_to_propagate not in self._type_mappings:
                    self._type_mappings[semantic_type_to_propagate] = set()
                compatible_name: str
                for compatible_name in compatible_fields_for_this_field:
                    self._type_mappings[semantic_type_to_propagate].add(compatible_name)
                    # Only set _field_to_semantic if it's not already more specific or doesn't exist
                    if (
                        self._field_to_semantic.get(compatible_name) is None
                        or self._field_to_semantic.get(compatible_name) == "unknown"
                    ):
                        self._field_to_semantic[compatible_name] = (
                            semantic_type_to_propagate
                        )
                    logger.debug(
                        f"  Mapping '{compatible_name}' to semantic_type '{semantic_type_to_propagate}' via compatible_with from field '{field_name}'"
                    )

        # Register model-level compatible_with for the model's main semantic type
        if (
            model_class_semantic_type
            and model_class_semantic_type != "unknown"
            and model_level_compatible_with
        ):
            logger.debug(
                f"Model '{model_class.__name__}' (type: {model_class_semantic_type}) declares model-level compatible_with: {model_level_compatible_with}"
            )
            if model_class_semantic_type not in self._type_mappings:
                self._type_mappings[model_class_semantic_type] = set()
            for compatible_model_name_alias in model_level_compatible_with:
                self._type_mappings[model_class_semantic_type].add(
                    compatible_model_name_alias
                )
                # This implies that these aliases also share this semantic type
                # If a model explicitly claims an alias via compatible_with, that alias should point to this model's semantic type.
                self._field_to_semantic[compatible_model_name_alias] = (
                    model_class_semantic_type
                )
                logger.debug(
                    f"  Mapping alias '{compatible_model_name_alias}' to model semantic_type '{model_class_semantic_type}'"
                )

    def _infer_model_semantic_type(self, model_class: Type[BaseModel]) -> str:
        """Infers a model's semantic type from its name if not specified."""
        name: str = model_class.__name__.lower()
        # More specific inferences first
        if "transcript" in name:
            return "transcript"
        if "chapters" in name:
            return "chapters"  # e.g., ChapterListOutput
        if "summary" in name:
            return "summary"
        if "image" in name:
            return "image"
        if "text" in name or "content" in name:
            return "text_content"
        # Add more common inferences here
        return "unknown"

    def are_compatible(self, source_field: str, target_field: str) -> bool:
        """Check if two field names are compatible (same semantic type)."""
        # Exact match
        if source_field == target_field:
            return True

        # Check semantic type match
        source_type = self._field_to_semantic.get(source_field)
        target_type = self._field_to_semantic.get(target_field)

        return source_type is not None and source_type == target_type

    def get_compatible_fields(self, field: str) -> Set[str]:
        """Get all field names compatible with the given field."""
        semantic_type = self._field_to_semantic.get(field)
        if semantic_type is None:
            return {field}  # Return just the field itself if no mapping exists

        return self._type_mappings[semantic_type]

    def get_type_for_value(self, value: Any) -> Optional[str]:
        """Try to determine the semantic type of a value."""
        if isinstance(value, BaseModel):
            for model_class, semantic_type in self._model_to_semantic.items():
                if isinstance(value, model_class):
                    return semantic_type
        return None

    def get_model_for_field(self, field_name: str) -> Optional[Type[BaseModel]]:
        """Get the most appropriate model for a field name."""
        if field_name not in self._field_to_model_field:
            return None

        # If multiple models are available, choose the most specific one
        models = self._field_to_model_field[field_name]
        if not models:
            return None

        # For now, just return the first one
        return next(iter(models.keys()))


def create_type_registry() -> TypeRegistry:
    """Create a new TypeRegistry instance with built-in models registered.

    This factory function creates a new registry and registers all built-in
    models. Each registry instance is isolated from others.

    Returns:
        A new TypeRegistry instance with built-in models registered
    """
    registry = TypeRegistry()

    # Register built-in models
    from src.core.type_models import (
        MediaPath,
        Segments,
        TextContent,
        TranscriptContent,
    )

    registry.register_model_class(TextContent)
    registry.register_model_class(TranscriptContent)
    registry.register_model_class(MediaPath)
    registry.register_model_class(Segments)

    return registry
