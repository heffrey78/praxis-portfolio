import os
import yaml
from pathlib import Path
from typing import Dict, Any, Optional, Type
from src.core.container_base import ContainerBase
from src.core.artifact_manager import ArtifactManager
from src.core.task_manager import TaskManager
from src.core.step_registry import StepRegistry
from src.core.pipeline_definition import PipelineDefinition, ParamDefinition, StepConfig
from src.core.orchestrator import PipelineOrchestrator
from src.core.providers import ServiceRegistry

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
            self._config["artifacts_dir"] = os.path.join(os.getcwd(), "artifacts")
            
        # Get OpenAI API key from environment or config
        if "openai_api_key" not in self._config:
            self._config["openai_api_key"] = os.environ.get("OPENAI_API_KEY", "")

        # Initialize core components
        artifacts_dir = Path(self._config["artifacts_dir"])
        self._instances[ArtifactManager] = ArtifactManager(artifacts_dir)
        self._instances[TaskManager] = TaskManager(artifacts_dir, self)
        self._instances[StepRegistry] = StepRegistry(self)
        self._instances[PipelineRegistry] = PipelineRegistry()
        self._instances[ServiceRegistry] = ServiceRegistry()
        
        # Load configurations
        self._load_pipeline_definitions()
        self._load_provider_config()
        
    async def _load_pipeline_definitions_async(self) -> None:
        """Load pipeline definitions from YAML files in the pipelines directory."""
        # Get the absolute path to the pipelines directory
        pipelines_dir = Path(os.getcwd()) / "src" / "pipelines"
        if not pipelines_dir.exists():
            return
            
        registry = self.get_pipeline_registry()
        for yaml_file in pipelines_dir.glob("*.yaml"):
            try:
                with open(yaml_file, "r") as f:
                    # Use safe_load which is less prone to arbitrary code execution
                    data = yaml.safe_load(f)
                
                # Load params if defined
                params = [
                    ParamDefinition(
                        name=param["name"],
                        required=param.get("required", True),
                        description=param.get("description", ""),
                        type=param.get("type", "string")
                    )
                    for param in data.get("params", [])
                ]
                    
                steps = [
                    StepConfig(
                        name=step["name"],
                        plugin=step["plugin"],
                        depends_on=step.get("depends_on", []),
                        fail_on_error=step.get("fail_on_error", True)
                    )
                    for step in data["steps"]
                ]
                
                pipeline = PipelineDefinition(
                    id=data["id"],
                    name=data.get("name", data["id"]),
                    description=data.get("description", ""),
                    params=params,
                    steps=steps
                )
                
                registry.register(pipeline)
            except Exception as e:
                # Log but don't crash on pipeline loading errors
                import logging
                logging.getLogger(__name__).error(f"Error loading pipeline from {yaml_file}: {e}")
    
    # For backwards compatibility, maintain a sync version that calls the async one if needed
    def _load_pipeline_definitions(self) -> None:
        """Synchronous wrapper for loading pipeline definitions."""
        try:
            import asyncio
            # If we're in an event loop, run the async version
            if asyncio.get_event_loop().is_running():
                # Create and run a task but don't block
                asyncio.create_task(self._load_pipeline_definitions_async())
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
        pipelines_dir = Path(os.getcwd()) / "src" / "pipelines"
        if not pipelines_dir.exists():
            logger.warning(f"Pipelines directory not found: {pipelines_dir}")
            return
            
        registry = self.get_pipeline_registry()
        for yaml_file in pipelines_dir.glob("*.yaml"):
            try:
                with open(yaml_file, "r") as f:
                    # Use safe_load which is less prone to arbitrary code execution
                    data = yaml.safe_load(f)
                
                # Load params if defined
                params = [
                    ParamDefinition(
                        name=param["name"],
                        required=param.get("required", True),
                        description=param.get("description", ""),
                        type=param.get("type", "string")
                    )
                    for param in data.get("params", [])
                ]
                    
                steps = [
                    StepConfig(
                        name=step["name"],
                        plugin=step["plugin"],
                        depends_on=step.get("depends_on", []),
                        fail_on_error=step.get("fail_on_error", True)
                    )
                    for step in data["steps"]
                ]
                
                pipeline = PipelineDefinition(
                    id=data["id"],
                    name=data.get("name", data["id"]),
                    description=data.get("description", ""),
                    params=params,
                    steps=steps
                )
                
                registry.register(pipeline)
                logger.debug(f"Loaded pipeline: {pipeline.id} from {yaml_file}")
            except Exception as e:
                # Log but don't crash on pipeline loading errors
                logger.error(f"Error loading pipeline from {yaml_file}: {e}")
    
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
