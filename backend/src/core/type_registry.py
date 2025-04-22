from typing import Dict, Set, List, Optional, Any, Union, Type, get_type_hints
import logging
from pydantic import BaseModel

logger = logging.getLogger(__name__)

# Import compatibility helpers
from src.plugins.plugin_base import get_model_fields, get_schema_extra, get_field_description

class TypeRegistry:
    """Registry for semantic type mappings between context field names.
    
    This registry handles mappings between different field names that represent
    the same semantic data type, allowing plugins to connect automatically without
    requiring exact field name matches.
    """
    
    def __init__(self):
        # Map semantic types to the field names that implement them
        self._type_mappings: Dict[str, Set[str]] = {
            "text_content": {"text", "transcript", "content", "timestamped_transcript"},
            "audio": {"audio_path", "audio_file"},
            "media": {"video_path", "audio_path", "image_path", "file_path"},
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
        # Get the semantic type from Config if available
        schema_extra = get_schema_extra(model_class)
        semantic_type = schema_extra.get("semantic_type")
        
        # If no semantic type specified, infer from class name
        if not semantic_type:
            name = model_class.__name__.lower()
            if "text" in name or "transcript" in name or "content" in name:
                semantic_type = "text_content"
            elif "audio" in name:
                semantic_type = "audio"
            elif "video" in name:
                semantic_type = "video"
            elif "image" in name:
                semantic_type = "image"
            else:
                semantic_type = "unknown"
        
        # Register the model with its semantic type
        self._model_to_semantic[model_class] = semantic_type
        
        # Register each field
        fields_dict = get_model_fields(model_class)
        for field_name, field in fields_dict.items():
            # Get compatible fields from field metadata if available
            compatible_fields = []
            
            # Try to get compatible_with from field metadata
            if hasattr(field, "json_schema_extra") and isinstance(field.json_schema_extra, dict):
                # Pydantic v2
                compatible_fields = field.json_schema_extra.get("compatible_with", [])
            elif hasattr(field, "field_info") and hasattr(field.field_info, "extra"):
                # Pydantic v1
                compatible_fields = field.field_info.extra.get("compatible_with", [])
            
            # Register compatible fields from model config
            model_compatible = schema_extra.get("compatible_with", [])
            compatible_fields.extend(model_compatible)
            
            # Add the field and its compatible fields to the mappings
            if semantic_type not in self._type_mappings:
                self._type_mappings[semantic_type] = set()
            
            self._type_mappings[semantic_type].add(field_name)
            self._field_to_semantic[field_name] = semantic_type
            
            for compatible in compatible_fields:
                self._type_mappings[semantic_type].add(compatible)
                self._field_to_semantic[compatible] = semantic_type
            
            # Register field mapping to model
            if field_name not in self._field_to_model_field:
                self._field_to_model_field[field_name] = {}
            self._field_to_model_field[field_name][model_class] = field_name
            
        logger.debug(f"Registered model {model_class.__name__} with semantic type '{semantic_type}'")
    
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

# Module-level singleton
_registry = None

def get_type_registry() -> TypeRegistry:
    """Get the global type registry singleton."""
    global _registry
    if _registry is None:
        _registry = TypeRegistry()
        # Register built-in models
        from src.core.type_models import TextContent, TranscriptContent, AudioPath, MediaPath, Segments
        _registry.register_model_class(TextContent)
        _registry.register_model_class(TranscriptContent)
        _registry.register_model_class(AudioPath)
        _registry.register_model_class(MediaPath)
        _registry.register_model_class(Segments)
    return _registry 