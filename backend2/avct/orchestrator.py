import os
import yaml
from typing import Dict, Set
from .pipeline_definition import PipelineDefinition
from .dag_executor import DAGExecutor
from .step_registry import StepRegistry
from .context import AVCTContext
from .step_config import StepConfig
from .artifact_manager import ArtifactManager

class PipelineOrchestrator:
    def __init__(self, step_registry: StepRegistry, artifact_manager: ArtifactManager, max_workers: int = 4):
        self.step_registry = step_registry
        self.artifact_manager = artifact_manager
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
                depends_on=step.get("depends_on", []),
                critical=step.get("critical", True)  # Default to True if not specified
            )
            for step in data["steps"]
        ]
        
        return PipelineDefinition(id=data["id"], steps=steps)

    def validate_pipeline(self, definition: PipelineDefinition) -> None:
        """Validate a pipeline definition for correctness."""
        # Check for duplicate step names
        step_names = {step.name for step in definition.steps}
        if len(step_names) != len(definition.steps):
            raise ValueError("Pipeline contains duplicate step names")

        # Check for invalid plugin references
        for step in definition.steps:
            if not self.step_registry.hasPlugin(step.plugin):
                raise ValueError(f"Step '{step.name}' references unknown plugin: '{step.plugin}'")

        # Check for invalid dependencies
        for step in definition.steps:
            for dep in step.depends_on:
                if dep not in step_names:
                    raise ValueError(f"Step '{step.name}' depends on unknown step: '{dep}'")

            # Check that critical steps only depend on other critical steps
            if step.critical:
                for dep in step.depends_on:
                    dep_step = next(s for s in definition.steps if s.name == dep)
                    if not dep_step.critical:
                        raise ValueError(
                            f"Critical step '{step.name}' cannot depend on non-critical step '{dep}'"
                        )

        # Detect cycles using DFS
        visited: Set[str] = set()
        rec_stack: Set[str] = set()

        def dfs(step_name: str) -> None:
            if step_name in rec_stack:
                raise ValueError(f"Pipeline contains a circular dependency at step: {step_name}")
            if step_name in visited:
                return

            visited.add(step_name)
            rec_stack.add(step_name)
            
            step = next(s for s in definition.steps if s.name == step_name)
            for dep in step.depends_on:
                dfs(dep)
                
            rec_stack.remove(step_name)

        # Run cycle detection for each step
        for step in definition.steps:
            if step.name not in visited:
                dfs(step.name)

    async def runPipeline(self, context: AVCTContext, pipelineId: str) -> None:
        """Run a pipeline with the given ID using the provided context."""
        definition = self.pipeline_definitions.get(pipelineId)
        if not definition:
            raise ValueError(f"Pipeline not found: {pipelineId}")

        # Validate pipeline before execution
        self.validate_pipeline(definition)

        # Use DAGExecutor to run steps in dependency order
        await self.dag_executor.executeDAG(definition.steps, self.step_registry, context)
