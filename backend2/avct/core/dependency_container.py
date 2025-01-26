import os
import yaml
from pathlib import Path
from typing import Dict, Any, Optional, Type
from avct.core.container_base import ContainerBase
from avct.core.artifact_manager import ArtifactManager
from avct.core.openai_client import OpenAIClient
from avct.core.task_manager import TaskManager
from avct.core.step_registry import StepRegistry
from avct.core.pipeline_definition import PipelineDefinition, ParamDefinition, StepConfig
from avct.core.orchestrator import PipelineOrchestrator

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
        self._instances[OpenAIClient] = OpenAIClient(api_key=self._config["openai_api_key"])
        self._instances[TaskManager] = TaskManager(artifacts_dir)
        self._instances[StepRegistry] = StepRegistry(self)
        self._instances[PipelineRegistry] = PipelineRegistry()
        
        # Load pipeline definitions
        self._load_pipeline_definitions()
        
    def _load_pipeline_definitions(self) -> None:
        """Load pipeline definitions from YAML files in the pipelines directory."""
        pipelines_dir = Path(__file__).parent.parent / "pipelines"
        if not pipelines_dir.exists():
            return
            
        registry = self.get_pipeline_registry()
        for yaml_file in pipelines_dir.glob("*.yaml"):
            with open(yaml_file, "r") as f:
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
        
    def get_artifact_manager(self) -> ArtifactManager:
        """Get the artifact manager instance."""
        return self._instances[ArtifactManager]
        
    def get_openai_client(self) -> OpenAIClient:
        """Get the OpenAI client instance."""
        return self._instances[OpenAIClient]
        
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

    def get_orchestrator(self) -> PipelineOrchestrator:
        """Get or create the pipeline orchestrator instance."""
        if PipelineOrchestrator not in self._instances:
            self._instances[PipelineOrchestrator] = PipelineOrchestrator(self)
        return self._instances[PipelineOrchestrator] 