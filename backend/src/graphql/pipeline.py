import strawberry
from typing import Optional, List, Dict, Any, Union
from strawberry.types import Info
from src.core.dependency_container import DependencyContainer
from src.core.context import PipelineContext
import asyncio
import json
from pathlib import Path
from dataclasses import dataclass, field

@strawberry.input
@dataclass
class PipelineRunInput:
    """Input type for running a dynamic pipeline."""
    base_pipeline: str
    url: str
    structured_overview: bool = strawberry.field(default=False)
    sections: bool = strawberry.field(default=False)
    qa_generation: bool = strawberry.field(default=False)
    content_summary: bool = strawberry.field(default=False)
    section_summaries: bool = strawberry.field(default=False)
    overwrite_existing: bool = strawberry.field(default=False)
    whisper_model: str = strawberry.field(default="tiny")
    language_model: str = strawberry.field(default="gpt-4")

@strawberry.type
@dataclass
class PipelineRunPayload:
    """Response type for pipeline run mutation."""
    task_id: str
    status: str

@strawberry.type
@dataclass
class ArtifactInfo:
    """Information about a pipeline artifact."""
    path: str
    type: str
    size: int

@strawberry.type
@dataclass
class ArtifactEntry:
    """Entry in the artifacts list."""
    name: str
    info: ArtifactInfo

@strawberry.type
@dataclass
class StepStatusPayload:
    """Status information for a pipeline step."""
    name: str
    plugin: str
    status: str
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    error: Optional[str] = None
    artifacts: List[ArtifactEntry] = field(default_factory=list)

@strawberry.type
@dataclass
class PipelineStatusPayload:
    """Response type for pipeline status query."""
    id: str
    task_id: str
    pipeline_id: str
    created_at: str
    status: str
    error: Optional[str] = None
    steps: List[StepStatusPayload] = field(default_factory=list)

@strawberry.scalar(description="JSON-like value that can be string, number, boolean, list, or object")
class JSONScalar:
    """Represents any JSON-serializable value."""
    @staticmethod
    def serialize(value: Any) -> Any:
        """Convert the value to a JSON-serializable format."""
        return value

    @staticmethod
    def parse_value(value: Any) -> Any:
        """Parse the value from JSON."""
        return value

@strawberry.type
@dataclass
class PipelineResultPayload:
    """Response type for pipeline results query."""
    task_id: str
    pipeline_id: str
    artifacts: List[ArtifactEntry]
    status: str

@strawberry.type
class Mutation:
    @strawberry.mutation
    async def run_dynamic_pipeline(self, input: PipelineRunInput, info: Info) -> PipelineRunPayload:
        """Run a dynamic pipeline with the specified configuration.
        
        Args:
            input: The pipeline configuration options
            info: GraphQL request info containing context
            
        Returns:
            PipelineRunPayload containing task_id and initial status
            
        Raises:
            Exception: If the pipeline is not found or other errors occur
        """
        # Convert input to dict with correct key names
        options = {
            "base_pipeline": input.base_pipeline,
            "url": input.url,
            "structured_overview": input.structured_overview,
            "sections": input.sections,
            "qa_generation": input.qa_generation,
            "content_summary": input.content_summary,
            "section_summaries": input.section_summaries,
            "overwrite_existing": input.overwrite_existing,
            "whisper_model": input.whisper_model,
            "language_model": input.language_model
        }
        
        # Get container and services
        container = info.context.container if hasattr(info.context, "container") else DependencyContainer()
        pipeline_registry = container.get_pipeline_registry()
        task_manager = container.get_task_manager()

        # Validate pipeline exists
        if not pipeline_registry.get(input.base_pipeline):
            raise Exception(f"Pipeline '{input.base_pipeline}' not found")

        # Create task and ensure directory structure exists
        task_id = task_manager.create_task(
            pipeline_id=input.base_pipeline,
            params=options
        )

        # Get task directory and ensure it exists
        task_dir = task_manager.get_task_dir(task_id)
        task_dir.mkdir(parents=True, exist_ok=True)
        (task_dir / "json").mkdir(exist_ok=True)
        (task_dir / "text").mkdir(exist_ok=True)

        # Schedule background execution
        asyncio.create_task(
            _run_pipeline_in_background(task_id, options, container, info)
        )

        # Get initial task details
        details = task_manager.get_task_details(task_id)
        if not details:
            raise Exception("Failed to get task details after creation")

        return PipelineRunPayload(
            task_id=task_id,
            status=details["status"]
        )

async def _run_pipeline_in_background(task_id: str, options: dict, container: DependencyContainer, info: Info) -> None:
    """Execute pipeline in background.
    
    Args:
        task_id: The unique identifier for this pipeline run
        options: Pipeline configuration options
        container: The dependency container to use
        info: GraphQL request info containing context
    """
    pipeline_registry = container.get_pipeline_registry()
    orchestrator = container.get_orchestrator()
    task_manager = container.get_task_manager()

    try:
        # Get pipeline definition
        pipeline = pipeline_registry.get(options["base_pipeline"])
        if not pipeline:
            task_manager.set_task_error(task_id, "Pipeline not found")
            task_manager.update_task_status(task_id, "failed")
            return

        # Map parameters to pipeline-specific names
        pipeline_params = {
            "video_url": options["url"],  # Map url to video_url for youtube_basic pipeline
            "structured_overview": options["structured_overview"],
            "sections": options["sections"],
            "qa_generation": options["qa_generation"],
            "content_summary": options["content_summary"],
            "section_summaries": options["section_summaries"],
            "overwrite_existing": options["overwrite_existing"],
            "whisper_model": options["whisper_model"],
            "language_model": options["language_model"]
        }

        # Create context with task ID and mapped parameters
        context = PipelineContext(
            task_id=task_id,
            artifact_manager=container.get_artifact_manager()
        )
        context["info"] = info
        context.update(pipeline_params)

        # Update task status to running
        task_manager.update_task_status(task_id, "running")

        # Run pipeline
        await orchestrator.run_pipeline(pipeline.id, context)

        # Update task status to completed
        task_manager.update_task_status(task_id, "completed")
    except Exception as e:
        error_msg = str(e)
        task_manager.set_task_error(task_id, error_msg)
        task_manager.update_task_status(task_id, "failed")
        # Don't re-raise the exception since this is running in the background

@strawberry.type
@dataclass
class ParamDefinition:
    """Definition of a pipeline parameter."""
    name: str
    required: bool
    description: str
    type: str
    default: Optional[JSONScalar] = None

@strawberry.type
@dataclass
class StepConfig:
    """Configuration for a pipeline step."""
    name: str
    plugin: str
    depends_on: List[str] = field(default_factory=list)
    fail_on_error: bool = True

@strawberry.type
@dataclass
class PipelineDefinition:
    """Definition of a pipeline."""
    id: str
    name: str
    description: str
    params: List[ParamDefinition] = field(default_factory=list)
    steps: List[StepConfig] = field(default_factory=list)

@strawberry.type
class Query:
    @strawberry.field
    def pipeline_status(self, task_id: str, info: Info) -> PipelineStatusPayload:
        """Get the status of a pipeline run.
        
        Args:
            task_id: The ID of the task to check (can be full UUID or first 8 characters)
            info: GraphQL request info containing context
            
        Returns:
            PipelineStatusPayload containing task details and status
            
        Raises:
            Exception: If the task is not found
        """
        container = info.context.container if hasattr(info.context, "container") else DependencyContainer()
        task_manager = container.get_task_manager()

        details = task_manager.get_task_details(task_id)
        if not details:
            raise Exception(f"Task '{task_id}' not found")

        # Convert steps' artifacts from dict to list
        steps = []
        for step in details.get("steps", []):
            artifacts_list = [
                ArtifactEntry(
                    name=name,
                    info=ArtifactInfo(
                        path=info["path"],
                        type=info["type"],
                        size=info["size"]
                    )
                )
                for name, info in step.get("artifacts", {}).items()
            ]
            step_payload = StepStatusPayload(
                name=step["name"],
                plugin=step["plugin"],
                status=step["status"],
                start_time=step.get("start_time"),
                end_time=step.get("end_time"),
                error=step.get("error"),
                artifacts=artifacts_list
            )
            steps.append(step_payload)

        return PipelineStatusPayload(
            id=details["id"],
            task_id=details["task_id"],
            pipeline_id=details["pipeline_id"],
            created_at=details["created_at"],
            status=details["status"],
            error=details.get("error"),
            steps=steps
        )

    @strawberry.field
    def processed_pipelines(self, info: Info) -> List[PipelineStatusPayload]:
        """Get a list of all processed pipelines.
        
        Args:
            info: GraphQL request info containing context
            
        Returns:
            List of PipelineStatusPayload containing task details and status
        """
        container = info.context.container if hasattr(info.context, "container") else DependencyContainer()
        task_manager = container.get_task_manager()
        
        # Get task history sorted by creation date (newest first)
        tasks = task_manager.get_task_history()
        
        # Convert to GraphQL type with proper artifact conversion
        result = []
        for task in tasks:
            # Convert steps' artifacts from dict to list
            steps = []
            for step in task.get("steps", []):
                artifacts_list = [
                    ArtifactEntry(
                        name=name,
                        info=ArtifactInfo(
                            path=info["path"],
                            type=info["type"],
                            size=info["size"]
                        )
                    )
                    for name, info in step.get("artifacts", {}).items()
                ]
                step_payload = StepStatusPayload(
                    name=step["name"],
                    plugin=step["plugin"],
                    status=step["status"],
                    start_time=step.get("start_time"),
                    end_time=step.get("end_time"),
                    error=step.get("error"),
                    artifacts=artifacts_list
                )
                steps.append(step_payload)
            
            result.append(PipelineStatusPayload(
                id=task["id"],
                task_id=task["task_id"],
                pipeline_id=task["pipeline_id"],
                created_at=task["created_at"],
                status=task["status"],
                error=task.get("error"),
                steps=steps
            ))
        
        return result

    @strawberry.field
    def pipeline_results(self, task_id: str, info: Info) -> PipelineResultPayload:
        """Get the results and artifacts from a completed pipeline run.
        
        Args:
            task_id: The ID of the task to get results for
            info: GraphQL request info containing context
            
        Returns:
            PipelineResultPayload containing task details and artifact information
            
        Raises:
            Exception: If the task is not found, not completed, or results cannot be loaded
        """
        container = info.context.container if hasattr(info.context, "container") else DependencyContainer()
        task_manager = container.get_task_manager()

        # Get task details
        details = task_manager.get_task_details(task_id)
        if not details:
            raise Exception(f"Task '{task_id}' not found")

        # Check if task is completed
        if details["status"] != "completed":
            raise Exception(f"Results not available - task status is '{details['status']}'")

        # Get task directory
        task_dir = task_manager.get_task_dir(task_id)
        if not task_dir.exists():
            raise Exception(f"Task directory not found: {task_id}")

        # Collect artifact information
        artifacts = []
        
        # Process JSON artifacts
        json_dir = task_dir / "json"
        if json_dir.exists():
            for file in json_dir.glob("*.json"):
                name = file.stem
                artifacts.append(ArtifactEntry(
                    name=name,
                    info=ArtifactInfo(
                        path=str(file.relative_to(task_dir)),
                        type="json",
                        size=file.stat().st_size
                    )
                ))
        
        # Process text artifacts
        text_dir = task_dir / "text"
        if text_dir.exists():
            for file in text_dir.glob("*.txt"):
                name = file.stem
                artifacts.append(ArtifactEntry(
                    name=name,
                    info=ArtifactInfo(
                        path=str(file.relative_to(task_dir)),
                        type="text",
                        size=file.stat().st_size
                    )
                ))
        
        # Process root directory artifacts
        for file in task_dir.glob("*.{json,txt}"):
            name = file.stem
            artifacts.append(ArtifactEntry(
                name=name,
                info=ArtifactInfo(
                    path=str(file.relative_to(task_dir)),
                    type=file.suffix.lstrip("."),
                    size=file.stat().st_size
                )
            ))

        if not artifacts:
            raise Exception(f"No artifacts found for task: {task_id}")

        return PipelineResultPayload(
            task_id=details["task_id"],
            pipeline_id=details["pipeline_id"],
            artifacts=artifacts,
            status=details["status"]
        )

    @strawberry.field
    def pipelines(self, info: Info) -> List[PipelineDefinition]:
        """Get all available pipeline definitions."""
        container = info.context.container if hasattr(info.context, "container") else DependencyContainer()
        pipeline_registry = container.get_pipeline_registry()
        pipelines = pipeline_registry.get_all()
        
        return [
            PipelineDefinition(
                id=pipeline.id,
                name=pipeline.name,
                description=pipeline.description,
                params=[
                    ParamDefinition(
                        name=param.name,
                        required=param.required,
                        description=param.description,
                        type=param.type,
                        default=param.default
                    )
                    for param in pipeline.params
                ],
                steps=[
                    StepConfig(
                        name=step.name,
                        plugin=step.plugin,
                        depends_on=step.depends_on,
                        fail_on_error=step.fail_on_error
                    )
                    for step in pipeline.steps
                ]
            )
            for pipeline in pipelines.values()
        ]
    
    @strawberry.field
    def pipeline(self, info: Info, id: str) -> Optional[PipelineDefinition]:
        """Get a specific pipeline definition."""
        container = info.context.container if hasattr(info.context, "container") else DependencyContainer()
        pipeline_registry = container.get_pipeline_registry()
        pipeline = pipeline_registry.get(id)
        
        if not pipeline:
            return None
            
        return PipelineDefinition(
            id=pipeline.id,
            name=pipeline.name,
            description=pipeline.description,
            params=[
                ParamDefinition(
                    name=param.name,
                    required=param.required,
                    description=param.description,
                    type=param.type,
                    default=param.default
                )
                for param in pipeline.params
            ],
            steps=[
                StepConfig(
                    name=step.name,
                    plugin=step.plugin,
                    depends_on=step.depends_on,
                    fail_on_error=step.fail_on_error
                )
                for step in pipeline.steps
            ]
        ) 