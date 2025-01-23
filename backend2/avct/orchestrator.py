import os
import yaml
from typing import Dict
from .pipeline_definition import PipelineDefinition
from .dag_executor import DAGExecutor
from .step_registry import StepRegistry
from .context import AVCTContext
from .step_config import StepConfig

class PipelineOrchestrator:
    def __init__(self, step_registry: StepRegistry, max_workers: int = 4):
        self.step_registry = step_registry
        self.pipeline_definitions: Dict[str, PipelineDefinition] = {}
        self.dag_executor = DAGExecutor(max_workers=max_workers)
        self._load_pipeline_definitions()

    def _load_pipeline_definitions(self) -> None:
        """Load all pipeline definitions from the pipelines directory."""
        pipeline_dir = os.path.join(os.path.dirname(__file__), "pipelines")
        for filename in os.listdir(pipeline_dir):
            if filename.endswith(".yaml"):
                pipeline_path = os.path.join(pipeline_dir, filename)
                definition = self._loadPipelineConfig(pipeline_path)
                self.pipeline_definitions[definition.id] = definition

    def _loadPipelineConfig(self, yaml_path: str) -> PipelineDefinition:
        """Load a pipeline definition from a YAML file."""
        with open(yaml_path, "r") as f:
            data = yaml.safe_load(f)
            
        steps = [
            StepConfig(
                name=step["name"],
                plugin=step["plugin"],
                depends_on=step.get("depends_on", [])
            )
            for step in data["steps"]
        ]
        
        return PipelineDefinition(id=data["id"], steps=steps)

    def runPipeline(self, context: AVCTContext, pipelineId: str) -> None:
        """Run a pipeline with the given ID using the provided context."""
        definition = self.pipeline_definitions.get(pipelineId)
        if not definition:
            raise ValueError(f"Pipeline not found: {pipelineId}")

        # Use DAGExecutor to run steps in dependency order
        self.dag_executor.executeDAG(definition.steps, self.step_registry, context)

    def _resolveDependencies(self, definition: PipelineDefinition):
        pass

    def _scheduleStepsInDAG(self, definition: PipelineDefinition):
        pass
