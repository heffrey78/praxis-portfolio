import logging
from typing import Any, Dict, Optional, Type, Set, Union, cast
from pydantic import BaseModel, create_model, Field
from pathlib import Path

from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager # Ensure this is the correct import path

logger = logging.getLogger(__name__)

class LegacyPluginAdapter(PluginBase):
    """Adapts legacy plugins (using requirements/outputs lists) to the modern interface."""

    def __init__(
        self,
        legacy_plugin_instance: PluginBase,
        # Add other base parameters if needed by PluginBase init
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None,
    ):
        """
        Initialize the adapter.

        Args:
            legacy_plugin_instance: An instantiated legacy plugin.
            artifact_manager: Artifact manager instance.
            config: Configuration dictionary.
            provider_manager: Provider manager instance.
        """
        # Call super().__init__ - crucial for base class setup
        # Pass the config *from the legacy plugin* if it has one, or the provided one
        plugin_config = getattr(legacy_plugin_instance, 'config', config)
        super().__init__(artifact_manager, plugin_config, provider_manager)

        self._legacy_plugin = legacy_plugin_instance
        self._plugin_name = getattr(legacy_plugin_instance, 'NAME', legacy_plugin_instance.__class__.__name__)
        
        # Dynamically create Pydantic models
        self._input_model = self._create_dynamic_input_model()
        self._output_model = self._create_dynamic_output_model()

        # Expose the models via class attributes for the connection resolver
        self.input = self._input_model
        self.output = self._output_model
        
        # Type hint self.cfg based on the legacy plugin's config or an empty dict
        self.cfg: Dict[str, Any] = plugin_config or {} # Legacy plugins often use dicts


    def _create_dynamic_input_model(self) -> Type[BaseModel]:
        """Dynamically create a Pydantic input model from legacy requirements."""
        requirements: Set[str] = getattr(self._legacy_plugin, 'requirements', set())
        fields: Dict[str, Any] = {}
        for req_name in requirements:
            # Assume all legacy inputs are required and type Any
            # Use default ... for required fields
            fields[req_name] = (Any, ...) 
            
        # Use plugin name in model name for clarity
        model_name = f"{self._plugin_name}_DynamicInput"
        # Use create_model correctly
        DynamicInputModel = create_model(model_name, **fields) # type: ignore
        return DynamicInputModel


    def _create_dynamic_output_model(self) -> Type[BaseModel]:
        """Dynamically create a Pydantic output model from legacy outputs."""
        outputs_list: Set[str] = getattr(self._legacy_plugin, 'outputs', set())
        fields: Dict[str, Any] = {}
        for out_name in outputs_list:
            # Assume all legacy outputs are optional (might not be set in context)
            # and type Any
            fields[out_name] = (Optional[Any], None) 
            
        # Use plugin name in model name for clarity
        model_name = f"{self._plugin_name}_DynamicOutput"
        # Use create_model correctly
        DynamicOutputModel = create_model(model_name, **fields) # type: ignore
        return DynamicOutputModel


    async def run(self, context: PipelineContext) -> Optional[BaseModel]:
        """
        Run the legacy plugin, capture context changes based on 'outputs', 
        and return a Pydantic model.
        """
        logger.debug(f"Running legacy plugin '{self._plugin_name}' via adapter.")

        # Run the legacy plugin (which modifies the context directly)
        await self._legacy_plugin.run(context)

        # If no dynamic output model was created (legacy plugin declared no outputs), return None
        if self.output is None:
            logger.debug(f"Legacy plugin '{self._plugin_name}' has no declared outputs. Adapter returning None.")
            return None

        # Extract values from the context based on the declared outputs
        output_data: Dict[str, Any] = {}
        # Use the dynamically created output model's fields as the keys to look for
        outputs_list: Set[str] = set(self.output.model_fields.keys()) 
        
        for key in outputs_list:
            if key in context: # Check the context *after* legacy run
                output_data[key] = context[key]
            else:
                # Field declared in 'outputs' but not found in context after run
                logger.warning(f"Legacy plugin '{self._plugin_name}' declared output '{key}' but it was not found in context after execution.")
                # Don't set to None here, let Pydantic handle default if field is optional
                # output_data[key] = None 

        # Validate and instantiate the dynamic output model
        try:
            # Use the stored output model type
            output_instance = self.output(**output_data) 
            logger.debug(f"Adapter created output model instance for '{self._plugin_name}': {output_instance.model_dump(exclude_unset=True)}")
            return output_instance
        except Exception as e:
            logger.error(f"Failed to create output model instance for legacy plugin '{self._plugin_name}': {e}", exc_info=True)
            # Return None or empty model on error?
            return None

    # --- Delegate other necessary PluginBase attributes/methods ---

    @property
    def NAME(self) -> str:
        return getattr(self._legacy_plugin, 'NAME', self._plugin_name)

    @property
    def VERSION(self) -> str:
        return getattr(self._legacy_plugin, 'VERSION', 'legacy')
        
    @property
    def DESCRIPTION(self) -> str:
        return getattr(self._legacy_plugin, 'DESCRIPTION', '(Legacy Plugin)')
        
    def validate_requirements(self, context: PipelineContext) -> None:
        # Use the legacy plugin's validation
        self._legacy_plugin.validate_requirements(context)

    # Add any other methods from PluginBase that might be called externally
    # For example, if there's a setup or teardown method.

    @property
    def is_legacy_adapter(self) -> bool:
        """Flag to identify this as an adapter instance."""
        return True

    # Add any other methods from PluginBase that might be called externally
    # For example, if there's a setup or teardown method. 