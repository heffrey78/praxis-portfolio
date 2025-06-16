import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Type

import yaml

from src.core.artifact_manager import ArtifactManager
from src.core.container_base import ContainerBase
from src.core.orchestrator import PipelineOrchestrator
from src.core.pipeline_definition import ParamDefinition, PipelineDefinition
from src.core.pipeline_plugin_factory import PipelinePluginFactory
from src.core.plugin_discovery import PluginDiscovery
from src.core.providers import ServiceRegistry
from src.core.step_config import LoopConfig, StepConfig
from src.core.step_registry import StepRegistry
from src.core.task_manager import TaskManager
from src.services.plugin_execution_service import PluginExecutionService


class PipelineRegistry:
    """Registry for pipeline definitions."""

    def __init__(self):
        self._pipelines: Dict[str, PipelineDefinition] = {}

    def register(self, pipeline: PipelineDefinition) -> None:
        """Register a pipeline definition."""
        self._pipelines[pipeline.id] = pipeline

    def get(self, pipeline_id: str) -> Optional[PipelineDefinition]:
        """Get a pipeline definition by ID."""
        return self._pipelines.get(pipeline_id)

    def get_all(self) -> Dict[str, PipelineDefinition]:
        """Get all registered pipeline definitions."""
        return dict(self._pipelines)


class DependencyContainer(ContainerBase):
    """Container for managing dependencies."""

    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        super().__init__()
        self._config = config or {}

        # Set default artifacts directory if not provided
        if "artifacts_dir" not in self._config:
            self._config["artifacts_dir"] = str(Path.cwd() / "artifacts")

        # Get OpenAI API key from environment or config
        if "openai_api_key" not in self._config:
            self._config["openai_api_key"] = os.environ.get("OPENAI_API_KEY", "")
        elif self._config["openai_api_key"]:
            os.environ.setdefault("OPENAI_API_KEY", self._config["openai_api_key"])

        # Initialize core components
        artifacts_dir = Path(self._config["artifacts_dir"])
        self._instances[ArtifactManager] = ArtifactManager(str(artifacts_dir))
        self._instances[TaskManager] = TaskManager(str(artifacts_dir), self)
        self._instances[StepRegistry] = StepRegistry(self)
        self._instances[PipelineRegistry] = PipelineRegistry()
        self._instances[ServiceRegistry] = ServiceRegistry()
        self._instances[PluginExecutionService] = PluginExecutionService(self)

        # Load configurations
        self._load_pipeline_definitions()
        self._load_provider_config()

        # Initialize pipeline plugin factory and register pipelines as plugins
        self._instances[PipelinePluginFactory] = PipelinePluginFactory(self)
        self._register_pipelines_as_plugins()

    async def _load_pipeline_definitions_async(self) -> None:
        """Load pipeline definitions from YAML files in the pipelines directory."""
        import json  # Ensure json is imported for this method
        import logging  # Ensure logging is imported for this method

        logger = logging.getLogger(__name__)  # Use the same logger pattern

        pipelines_dir = Path.cwd() / "src" / "pipelines"
        if not pipelines_dir.exists():
            logger.warning(f"Pipelines directory not found: {pipelines_dir}")
            return

        registry = self.get_pipeline_registry()
        logger.info(f"Asynchronously loading pipeline definitions from {pipelines_dir}")
        for yaml_file in pipelines_dir.glob("*.yaml"):
            try:
                logger.debug(f"Async processing pipeline file: {yaml_file}")
                with yaml_file.open("r") as f:
                    data = yaml.safe_load(f)

                # DIAGNOSTIC START for url_processor (in async)
                if "url_processor.yaml" in str(yaml_file):
                    logger.debug(
                        f"DIAGNOSTIC ASYNC (url_processor): Raw data loaded from YAML: {data}"
                    )
                    first_step_config_data = None
                    if (
                        isinstance(data, dict)
                        and "steps" in data
                        and isinstance(data["steps"], list)
                        and len(data["steps"]) > 0
                    ):
                        if isinstance(data["steps"][0], dict):
                            first_step_config_data = data["steps"][0].get("config")
                            logger.debug(
                                f"DIAGNOSTIC ASYNC (url_processor): Config for first step (extract_urls_from_text): {first_step_config_data}"
                            )
                        else:
                            logger.debug(
                                f"DIAGNOSTIC ASYNC (url_processor): First step data is not a dictionary: {data['steps'][0]}"
                            )

                        try:
                            import tempfile

                            # Use a secure temporary file rather than a predictable path
                            with tempfile.NamedTemporaryFile(
                                delete=False,
                                mode="w",
                                suffix=".json",
                                prefix="url_processor_parsed_step0_config_ASYNC_",
                            ) as tmp_file:
                                json.dump(first_step_config_data, tmp_file, indent=2)
                                diag_yaml_path = tmp_file.name

                            logger.debug(
                                "DIAGNOSTIC ASYNC (url_processor): Saved first step config to %s",
                                diag_yaml_path,
                            )
                        except Exception as diag_yaml_e:
                            logger.debug(
                                f"DIAGNOSTIC ASYNC (url_processor): Error saving first step config: {diag_yaml_e}"
                            )
                    else:
                        logger.debug(
                            f"DIAGNOSTIC ASYNC (url_processor): 'steps' key not found or not as expected. Data type: {type(data)}, Keys: {list(data.keys()) if isinstance(data, dict) else 'N/A'}"
                        )
                # DIAGNOSTIC END (in async)

                # Load params if defined
                params = [
                    ParamDefinition(
                        name=param["name"],
                        required=param.get("required", True),
                        description=param.get("description", ""),
                        type=param.get("type", "string"),
                    )
                    for param in data.get("params", [])
                ]

                # Load steps with proper loop_config handling
                steps = self._parse_step_configs(data["steps"])

                pipeline = PipelineDefinition(
                    id=data["id"],
                    name=data.get("name", data["id"]),
                    description=data.get("description", ""),
                    params=params,
                    steps=steps,
                )

                registry.register(pipeline)
                logger.debug(f"Loaded pipeline: {pipeline.id} from {yaml_file}")
            except Exception as e:
                logger.error(f"Error loading pipeline from {yaml_file}: {e}")

    # For backwards compatibility, maintain a sync version that calls the async one if needed
    def _load_pipeline_definitions(self) -> None:
        """Synchronous wrapper for loading pipeline definitions."""
        try:
            import asyncio

            # If we're in an event loop, run the async version
            if asyncio.get_event_loop().is_running():
                # Use the sync version even inside an event loop to ensure loading completes
                self._load_pipeline_definitions_sync()
            else:
                # Create a new event loop for this operation
                loop = asyncio.new_event_loop()
                try:
                    loop.run_until_complete(self._load_pipeline_definitions_async())
                finally:
                    loop.close()
        except (RuntimeError, ImportError):
            # If asyncio is not available or no event loop, use sync loading
            self._load_pipeline_definitions_sync()

    def _load_pipeline_definitions_sync(self) -> None:
        """Synchronous implementation of pipeline loading."""
        import logging

        logger = logging.getLogger(__name__)

        # Get the absolute path to the pipelines directory
        pipelines_dir = Path.cwd() / "src" / "pipelines"
        if not pipelines_dir.exists():
            logger.warning(f"Pipelines directory not found: {pipelines_dir}")
            return

        logger.info(f"Loading pipeline definitions from {pipelines_dir}")

        registry = self.get_pipeline_registry()
        for yaml_file in pipelines_dir.glob("*.yaml"):
            try:
                logger.debug(f"Processing pipeline file: {yaml_file}")
                with yaml_file.open("r") as f:
                    # Use safe_load which is less prone to arbitrary code execution
                    data = yaml.safe_load(f)

                # DIAGNOSTIC START for url_processor
                if "url_processor.yaml" in str(yaml_file):
                    logger.debug(
                        f"DIAGNOSTIC (url_processor): Raw data loaded from YAML: {data}"
                    )
                    first_step_config_data = None
                    if (
                        isinstance(data, dict)
                        and "steps" in data
                        and isinstance(data["steps"], list)
                        and len(data["steps"]) > 0
                    ):
                        # Ensure step is a dictionary before calling .get()
                        if isinstance(data["steps"][0], dict):
                            first_step_config_data = data["steps"][0].get("config")
                            logger.debug(
                                f"DIAGNOSTIC (url_processor): Config for first step (extract_urls_from_text): {first_step_config_data}"
                            )
                        else:
                            logger.debug(
                                f"DIAGNOSTIC (url_processor): First step data is not a dictionary: {data['steps'][0]}"
                            )

                        # Also dump this to a file for detailed inspection
                        try:
                            import json  # Ensure json is imported here if not globally
                            import tempfile

                            with tempfile.NamedTemporaryFile(
                                delete=False,
                                mode="w",
                                suffix=".json",
                                prefix="url_processor_parsed_step0_config_",
                            ) as tmp_file:
                                json.dump(first_step_config_data, tmp_file, indent=2)
                                diag_yaml_path = tmp_file.name

                            logger.debug(
                                "DIAGNOSTIC (url_processor): Saved first step config to %s",
                                diag_yaml_path,
                            )
                        except Exception as diag_yaml_e:
                            logger.debug(
                                f"DIAGNOSTIC (url_processor): Error saving first step config: {diag_yaml_e}"
                            )
                    else:
                        logger.debug(
                            f"DIAGNOSTIC (url_processor): 'steps' key not found or not as expected in parsed data. Data type: {type(data)}, Keys: {list(data.keys()) if isinstance(data, dict) else 'N/A'}"
                        )
                # DIAGNOSTIC END

                # Load params if defined
                params = [
                    ParamDefinition(
                        name=param["name"],
                        required=param.get("required", True),
                        description=param.get("description", ""),
                        type=param.get("type", "string"),
                    )
                    for param in data.get("params", [])
                ]

                # Load steps with proper loop_config handling
                steps = self._parse_step_configs(data["steps"])

                pipeline = PipelineDefinition(
                    id=data["id"],
                    name=data.get("name", data["id"]),
                    description=data.get("description", ""),
                    params=params,
                    steps=steps,
                )

                registry.register(pipeline)
                logger.debug(f"Loaded pipeline: {pipeline.id} from {yaml_file}")
            except Exception as e:
                # Log but don't crash on pipeline loading errors
                logger.error(f"Error loading pipeline from {yaml_file}: {e}")

    def _parse_step_configs(self, step_data: List[Dict[str, Any]]) -> List[StepConfig]:
        """Parse step configurations from YAML data, handling loop_config recursively.

        Args:
            step_data: List of step configuration dictionaries from YAML

        Returns:
            List of StepConfig objects with properly parsed loop_config
        """
        import json  # Ensure json is imported for this method scope
        import logging  # Ensure logging is imported for this method scope

        logger = logging.getLogger(__name__)  # Use the same logger pattern
        steps = []

        for _step_index, step in enumerate(step_data):
            # DIAGNOSTIC for specific step config within _parse_step_configs
            if step.get("name") == "extract_urls_from_text":
                parsed_config_for_step = step.get("config", {})
                logger.debug(
                    f"DIAGNOSTIC (_parse_step_configs for 'extract_urls_from_text'): Step data: {step}"
                )
                logger.debug(
                    f"DIAGNOSTIC (_parse_step_configs for 'extract_urls_from_text'): Config obtained by step.get('config', {{}}): {parsed_config_for_step}"
                )
                try:
                    import tempfile

                    with tempfile.NamedTemporaryFile(
                        delete=False,
                        mode="w",
                        suffix=".json",
                        prefix="parse_step_configs_extract_urls_",
                    ) as tmp_file:
                        json.dump(parsed_config_for_step, tmp_file, indent=2)
                        diag_path = tmp_file.name

                    logger.debug(
                        "DIAGNOSTIC (_parse_step_configs for 'extract_urls_from_text'): Saved config to %s",
                        diag_path,
                    )
                except Exception as e_diag_psc:
                    logger.debug(
                        f"DIAGNOSTIC (_parse_step_configs for 'extract_urls_from_text'): Error saving config: {e_diag_psc}"
                    )

            # Parse loop_config if present
            loop_config = None
            if "loop_config" in step:
                loop_data = step["loop_config"]

                # Parse body steps recursively
                body_steps = []
                if "body" in loop_data:
                    body_steps = self._parse_step_configs(loop_data["body"])

                # Create LoopConfig object
                loop_config = LoopConfig(
                    body=body_steps,
                    collection=loop_data.get("collection"),
                    item_name=loop_data.get("item_name"),
                    index_name=loop_data.get("index_name"),
                    result_name=loop_data.get("result_name"),
                    count=loop_data.get("count"),
                    delay=loop_data.get("delay"),
                    fail_fast=loop_data.get("fail_fast", False),
                    max_iterations=loop_data.get("max_iterations", 100),
                    condition=loop_data.get("condition"),
                )

            # Create StepConfig with optional loop_config and connections
            step_config = StepConfig(
                name=step["name"],
                plugin=step["plugin"],
                depends_on=step.get("depends_on", []),
                fail_on_error=step.get("fail_on_error", True),
                loop_config=loop_config,
                config=step.get("config", {}),
                connections=step.get("connections"),
            )

            steps.append(step_config)

        return steps

    def get_artifact_manager(self) -> ArtifactManager:
        """Get the artifact manager instance."""
        return self._instances[ArtifactManager]

    def get_task_manager(self) -> TaskManager:
        """Get the task manager instance."""
        return self._instances[TaskManager]

    def get_step_registry(self) -> StepRegistry:
        """Get the step registry instance."""
        return self._instances[StepRegistry]

    def get_pipeline_registry(self) -> PipelineRegistry:
        """Get the pipeline registry instance."""
        return self._instances[PipelineRegistry]

    def get_plugin_service(self):
        """Get or create the plugin service instance."""
        # Import here to avoid circular imports
        from src.services.plugin_service import PluginService

        if PluginService not in self._instances:
            plugin_discovery = PluginDiscovery(self._get_plugins_dir())
            self._instances[PluginService] = PluginService(plugin_discovery)
        return self._instances[PluginService]

    def get_agent_info_service(self):
        """Get or create the agent info service instance."""
        # Import here to avoid circular imports
        from src.services.agent_info_service import AgentInfoService

        if AgentInfoService not in self._instances:
            self._instances[AgentInfoService] = AgentInfoService(self._get_agents_dir())
        return self._instances[AgentInfoService]

    def _get_plugins_dir(self) -> Path:
        """Get the plugins directory path."""
        return Path.cwd() / "src" / "plugins"

    def _get_agents_dir(self) -> Path:
        """Get the agents directory path."""
        return Path.cwd() / "agents"

    def register_instance(self, cls: Type, instance: Any) -> None:
        """Register a custom instance for a type."""
        self._instances[cls] = instance

    def get_instance(self, cls: Type) -> Any:
        """Get a registered instance for a type."""
        return self._instances.get(cls)

    def _load_provider_config(self) -> None:
        """Load provider configuration from YAML."""
        config_path = Path(__file__).parent.parent / "config" / "providers.yaml"
        if not config_path.exists():
            return
        registry = self.get_service_registry()
        registry.load_config(config_path)

    def get_service_registry(self) -> ServiceRegistry:
        """Get the service registry instance."""
        return self._instances[ServiceRegistry]

    def get_orchestrator(self) -> PipelineOrchestrator:
        """Get or create the pipeline orchestrator instance."""
        if PipelineOrchestrator not in self._instances:
            self._instances[PipelineOrchestrator] = PipelineOrchestrator(self)
        return self._instances[PipelineOrchestrator]

    def get_plugin_execution_service(self) -> PluginExecutionService:
        """Get the plugin execution service instance."""
        return self._instances[PluginExecutionService]

    def get_pipeline_plugin_factory(self) -> PipelinePluginFactory:
        """Get the pipeline plugin factory instance."""
        return self._instances[PipelinePluginFactory]

    def _register_pipelines_as_plugins(self) -> None:
        """Register all pipeline definitions as plugins in the step registry."""
        import logging

        logger = logging.getLogger(__name__)

        try:
            pipeline_plugin_factory = self.get_pipeline_plugin_factory()
            step_registry = self.get_step_registry()

            pipeline_plugin_factory.register_pipelines_as_plugins(step_registry)

            registered_plugins = (
                pipeline_plugin_factory.get_registered_pipeline_plugins()
            )
            logger.info(
                f"Successfully registered {len(registered_plugins)} pipeline plugins"
            )

        except Exception as e:
            logger.error(f"Failed to register pipelines as plugins: {e}")
            # Don't raise here to avoid breaking container initialization
