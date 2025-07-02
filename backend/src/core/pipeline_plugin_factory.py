"""Factory for creating and registering pipeline plugins."""

import logging
from typing import Any, Dict, List, Optional, Type

from typing_extensions import override

from src.core.pipeline_definition import PipelineDefinition
from src.core.pipeline_plugin import PipelinePlugin
from src.plugins.plugin_base import PluginBase

logger = logging.getLogger(__name__)


class PipelinePluginFactory:
    """Factory for creating pipeline plugins from pipeline definitions."""

    def __init__(self, dependency_container: Any) -> None:
        """Initialize the factory with a dependency container.

        Args:
            dependency_container: The dependency container for accessing services
        """
        self.dependency_container = dependency_container
        self._registered_pipeline_plugins: Dict[str, Type[PipelinePlugin]] = {}

    def create_pipeline_plugin_class(
        self, pipeline_definition: PipelineDefinition
    ) -> Type[PipelinePlugin]:
        """Create a dynamic plugin class for a pipeline definition.

        Args:
            pipeline_definition: The pipeline definition to wrap

        Returns:
            A new plugin class that wraps the pipeline
        """
        from typing import ClassVar
        from typing import Optional as TypingOptional

        from pydantic import BaseModel, Field, create_model

        # Create a unique class name for this pipeline plugin
        class_name = f"Pipeline_{pipeline_definition.id.replace('-', '_').replace('.', '_')}_Plugin"

        # Create dynamic InputModel based on pipeline params
        input_fields: Dict[str, Any] = {}
        for param in pipeline_definition.params:
            # Map param types to Python types
            python_type: type[Any] = str  # default
            if param.type == "string":
                python_type = str
            elif param.type == "int" or param.type == "integer":
                python_type = int
            elif param.type == "float":
                python_type = float
            elif param.type == "bool" or param.type == "boolean":
                python_type = bool
            elif param.type == "list":
                python_type = List[Any]
            elif param.type == "dict":
                python_type = Dict[str, Any]

            # Create field with proper optionality
            if param.required:
                input_fields[param.name] = (
                    python_type,
                    Field(description=param.description or f"Parameter {param.name}"),
                )
            else:
                input_fields[param.name] = (
                    TypingOptional[python_type],
                    Field(
                        default=None,
                        description=param.description
                        or f"Optional parameter {param.name}",
                    ),
                )

        # Create dynamic InputModel if there are params
        DynamicInputModel = None
        if input_fields:
            DynamicInputModel = create_model(f"{class_name}_Input", **input_fields)

        # Create dynamic OutputModel with the pipeline result
        output_field_name = f"{pipeline_definition.id}_result"
        output_fields: Dict[str, Any] = {
            output_field_name: (
                Dict[str, Any],
                Field(description=f"Result from {pipeline_definition.name}"),
            )
        }
        DynamicOutputModel = create_model(
            f"{class_name}_Output",
            **output_fields,
        )

        # Capture dependency_container in closure
        dependency_container_ref = self.dependency_container

        # Create the class dynamically
        class DynamicPipelinePlugin(PipelinePlugin):
            """Dynamically created pipeline plugin class."""

            # Set the dynamic models as class attributes
            InputModel: ClassVar[Optional[Type[BaseModel]]] = DynamicInputModel
            OutputModel: ClassVar[Optional[Type[BaseModel]]] = DynamicOutputModel

            def __init__(
                self,
                artifact_manager: Optional[Any] = None,
                config: Optional[Dict[str, Any]] = None,
                provider_manager: Optional[Any] = None,
            ) -> None:
                super().__init__(
                    pipeline_definition=pipeline_definition,
                    artifact_manager=artifact_manager,
                    config=config,
                    provider_manager=provider_manager,
                )

                # Set the dependency container for pipeline execution
                self.set_dependency_container(dependency_container_ref)

        # Set the class name for debugging purposes
        DynamicPipelinePlugin.__name__ = class_name
        DynamicPipelinePlugin.__qualname__ = class_name

        return DynamicPipelinePlugin

    def register_pipelines_as_plugins(self, step_registry: Any) -> None:
        """Register all available pipelines as plugins in the step registry.

        Args:
            step_registry: The step registry to register plugins with
        """
        pipeline_registry = self.dependency_container.get_pipeline_registry()
        all_pipelines = pipeline_registry.get_all()

        logger.info(f"Registering {len(all_pipelines)} pipelines as plugins")

        for pipeline_id, pipeline_definition in all_pipelines.items():
            try:
                # Create a plugin name with prefix to avoid conflicts
                plugin_name = f"pipeline_{pipeline_id}"

                # Skip if already registered (avoid conflicts with regular plugins)
                if step_registry.hasPlugin(plugin_name):
                    logger.debug(
                        f"Plugin name '{plugin_name}' already exists, skipping pipeline {pipeline_id}"
                    )
                    continue

                # Create the plugin class
                plugin_class = self.create_pipeline_plugin_class(pipeline_definition)

                # Register with the step registry
                step_registry.register_plugin(plugin_name, plugin_class)

                # Store for tracking
                self._registered_pipeline_plugins[plugin_name] = plugin_class

                logger.debug(
                    f"Registered pipeline '{pipeline_id}' as plugin '{plugin_name}'"
                )

            except Exception as e:
                logger.error(
                    f"Failed to register pipeline '{pipeline_id}' as plugin: {e}"
                )

    def get_registered_pipeline_plugins(self) -> Dict[str, Type[PipelinePlugin]]:
        """Get all registered pipeline plugin classes.

        Returns:
            Dictionary mapping plugin names to plugin classes
        """
        return dict(self._registered_pipeline_plugins)

    def is_pipeline_plugin(self, plugin_name: str) -> bool:
        """Check if a plugin is a pipeline plugin.

        Args:
            plugin_name: The name of the plugin to check

        Returns:
            True if the plugin is a pipeline plugin
        """
        return plugin_name in self._registered_pipeline_plugins

    def get_pipeline_definition_for_plugin(
        self, plugin_name: str
    ) -> Optional[PipelineDefinition]:
        """Get the pipeline definition for a pipeline plugin.

        Args:
            plugin_name: The name of the pipeline plugin

        Returns:
            The pipeline definition if found, None otherwise
        """
        if not self.is_pipeline_plugin(plugin_name):
            return None

        # Extract the pipeline ID from the plugin name
        if plugin_name.startswith("pipeline_"):
            pipeline_id = plugin_name[len("pipeline_") :]
            pipeline_registry = self.dependency_container.get_pipeline_registry()
            return pipeline_registry.get(pipeline_id)

        return None


class AgentPlugin(PluginBase):
    """Stub implementation for agent plugins.

    This is a placeholder for future agentic framework integration.
    """

    def __init__(
        self,
        artifact_manager: Optional[Any] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None,
    ) -> None:
        super().__init__(artifact_manager, config, provider_manager)
        self.logger = logging.getLogger("praxis.agent_plugin")

    @override
    async def run(self, context: Any) -> None:
        """Stub implementation for agent execution."""
        self.logger.warning("Agent plugin execution not yet implemented")
        raise NotImplementedError("Agent plugin functionality is not yet implemented")
