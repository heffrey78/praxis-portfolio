import strawberry
from typing import Optional, List, Dict, Any, Union
from strawberry.types import Info
from src.core.dependency_container import DependencyContainer
from src.core.context import PipelineContext
from src.core.dag_executor import StepProgress
import asyncio
import json
from pathlib import Path
from dataclasses import dataclass, field
import yaml
from datetime import datetime
import logging
from src.core.pipeline_definition import PipelineDefinition as CorePipelineDefinition, ParamDefinition as CoreParamDefinition, StepConfig as CoreStepConfig
from src.core.task_manager import TaskManager
from src.core.pipeline_operations import execute_step_rerun
from .context import GraphQLContext
from src.api.pipeline import PipelineStatusResponse as CorePipelineStatusResponse, StepStatusResponse as CoreStepStatusResponse, ArtifactInfo as CoreArtifactInfo # Import API models

logger = logging.getLogger(__name__)

@strawberry.input
@dataclass
class PipelineRunInput:
    """Input type for running a dynamic pipeline."""
    pipeline: str
    url: str
    structured_overview: bool = strawberry.field(default=False)
    sections: bool = strawberry.field(default=False)
    qa_generation: bool = strawberry.field(default=False)
    content_summary: bool = strawberry.field(default=False)
    section_summaries: bool = strawberry.field(default=False)
    overwrite_existing: bool = strawberry.field(default=False)
    whisper_model: str = strawberry.field(default="tiny")
    language_model: str = strawberry.field(default="gpt-4o-mini")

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

# @strawberry.type
# @dataclass
# class StepStatusPayload:
#     """Status information for a pipeline step."""
#     name: str
#     plugin: str
#     status: str
#     start_time: Optional[float] = None
#     end_time: Optional[float] = None
#     error: Optional[str] = None
#     artifacts: List[ArtifactEntry] = field(default_factory=list)

# @strawberry.type
# @dataclass
# class PipelineStatusPayload:
#     """Response type for pipeline status query."""
#     id: str
#     task_id: str
#     pipeline_id: str
#     created_at: str
#     status: str
#     error: Optional[str] = None
#     steps: List[StepStatusPayload] = field(default_factory=list)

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
class StepProgressPayload:
    """Progress information for a pipeline step."""
    name: str
    plugin:str
    status: str
    start_time: Optional[float] = strawberry.field(name="startTime", default=None)
    end_time: Optional[float] = strawberry.field(name="endTime", default=None)
    error: Optional[str] = None
    artifacts: List[ArtifactEntry] = field(default_factory=list)

@strawberry.type
@dataclass
class PipelineResultPayload:
    """Response type for pipeline results query."""
    task_id: str = strawberry.field(name="taskId")
    pipeline_id: str = strawberry.field(name="pipelineId")
    artifacts: List[ArtifactEntry]
    status: str
    steps: List[StepProgressPayload] = strawberry.field(name="steps", default_factory=list)
    params: Optional[JSONScalar] = None
    created_at: Optional[str] = strawberry.field(name="createdAt", default=None)
    error: Optional[str] = None

@strawberry.type
@dataclass
class DeletePipelineTaskResponse:
    """Response type for deletePipelineTask mutation."""
    success: bool
    message: str

@strawberry.type
class Mutation:
    @strawberry.mutation
    async def pipeline_run(self, input: PipelineRunInput, info: Info) -> PipelineRunPayload:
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
            "pipeline": input.pipeline,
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
        if not pipeline_registry.get(input.pipeline):
            raise Exception(f"Pipeline '{input.pipeline}' not found")

        # Create task and ensure directory structure exists
        task_id = task_manager.create_task(
            pipeline_id=input.pipeline,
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
        
    @strawberry.mutation
    async def delete_pipeline_task(self, task_id: str, info: Info) -> DeletePipelineTaskResponse:
        """Delete a pipeline task and its associated artifacts.
        
        Args:
            task_id: The ID of the task to delete
            info: GraphQL request info containing context
            
        Returns:
            DeletePipelineTaskResponse with success flag and message
            
        Raises:
            Exception: If there's an error deleting the task
        """
        # Get dependency container
        container = info.context.container if hasattr(info.context, "container") else DependencyContainer()
        task_manager = container.get_task_manager()
        
        try:
            # Get task details first to check if it exists
            task_details = task_manager.get_task_details(task_id)
            if not task_details:
                return DeletePipelineTaskResponse(
                    success=False,
                    message=f"Task '{task_id}' not found"
                )
            
            # Try to delete the task
            result = task_manager.delete_task(task_id)
            
            if result:
                return DeletePipelineTaskResponse(
                    success=True,
                    message=f"Task '{task_id}' deleted successfully"
                )
            else:
                return DeletePipelineTaskResponse(
                    success=False,
                    message=f"Failed to delete task '{task_id}'"
                )
                
        except ValueError as e:
            # Handle specific errors from TaskManager
            return DeletePipelineTaskResponse(
                success=False,
                message=str(e)
            )
        except Exception as e:
            # Handle other errors
            return DeletePipelineTaskResponse(
                success=False,
                message=f"Error deleting task: {str(e)}"
            )

    @strawberry.mutation
    async def rerun_pipeline_step(self, task_id: str, step_name: str, info: Info) -> "RerunStepResponse":
        """Rerun a specific step of a previously executed pipeline."""
        # Import resolver locally to avoid circular dependency issues if needed
        from .pipeline import rerun_pipeline_step_resolver 
        return await rerun_pipeline_step_resolver(task_id, step_name, info)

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
        pipeline = pipeline_registry.get(options["pipeline"])
        if not pipeline:
            task_manager.set_task_error(task_id, "Pipeline not found")
            task_manager.update_task_status(task_id, "failed")
            return

        # Set up a progress callback to update step statuses
        def progress_callback(pipeline_id: str, progress: StepProgress) -> None:
            task_manager.update_step_progress(
                task_id=task_id,
                step_name=progress.step_name,
                status=progress.status,
                error=str(progress.error) if progress.error else None,
                start_time=progress.start_time,
                end_time=progress.end_time
            )
        
        # Register the progress callback
        orchestrator.set_progress_callback(progress_callback)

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
@dataclass
class PipelineYAML:
    id: str
    yaml: str

@strawberry.type
class Query:
    # @strawberry.field
    # def pipeline_status(self, task_id: str, info: Info) -> PipelineStatusPayload:
    #     """Get the status of a pipeline run.
        
    #     Args:
    #         task_id: The ID of the task to check (can be full UUID or first 8 characters)
    #         info: GraphQL request info containing context
            
    #     Returns:
    #         PipelineStatusPayload containing task details and status
            
    #     Raises:
    #         Exception: If the task is not found
    #     """
    #     container = info.context.container if hasattr(info.context, "container") else DependencyContainer()
    #     task_manager = container.get_task_manager()

    #     details = task_manager.get_task_details(task_id)
    #     if not details:
    #         raise Exception(f"Task '{task_id}' not found")

    #     # Convert steps' artifacts from dict to list
    #     steps = []
    #     for step in details.get("steps", []):
    #         artifacts_list = [
    #             ArtifactEntry(
    #                 name=name,
    #                 info=ArtifactInfo(
    #                     path=info["path"],
    #                     type=info["type"],
    #                     size=info["size"]
    #                 )
    #             )
    #             for name, info in step.get("artifacts", {}).items()
    #         ]
    #         step_payload = StepStatusPayload(
    #             name=step["name"],
    #             plugin=step["plugin"],
    #             status=step["status"],
    #             start_time=step.get("start_time"),
    #             end_time=step.get("end_time"),
    #             error=step.get("error"),
    #             artifacts=artifacts_list
    #         )
    #         steps.append(step_payload)

    #     return PipelineStatusPayload(
    #         id=details["id"],
    #         task_id=details["task_id"],
    #         pipeline_id=details["pipeline_id"],
    #         created_at=details["created_at"],
    #         status=details["status"],
    #         error=details.get("error"),
    #         steps=steps
    #     )

    @strawberry.field
    def pipeline_status(self, info: Info, task_id: Optional[str] = None) -> List[PipelineResultPayload]:
        """Get the results and artifacts from completed pipeline runs.
        
        Args:
            task_id: Optional ID of a specific task to get results for. If not provided, returns all completed tasks.
            info: GraphQL request info containing context
            
        Returns:
            List of PipelineResultPayload containing task details and artifact information
            
        Raises:
            Exception: If the task is not found, not completed, or results cannot be loaded
        """
        container = info.context.container if hasattr(info.context, "container") else DependencyContainer()
        task_manager = container.get_task_manager()
        pipeline_registry = container.get_pipeline_registry()

        # Get task details directly from task history
        try:
            tasks = task_manager._read_task_history()
            if not tasks:
                raise Exception("No tasks found")
            
            # Filter for a specific task if task_id is provided
            if task_id:
                if task_id not in tasks:
                    raise Exception(f"Task '{task_id}' not found")
                tasks_to_process = {task_id: tasks[task_id]}
            else:
                # Filter for only completed tasks if we're processing all
                tasks_to_process = {tid: t for tid, t in tasks.items() if t.get("status") == "completed"}
                
                if not tasks_to_process:
                    raise Exception("No completed tasks found")
                
        except Exception as e:
            raise Exception(f"Error loading task history: {str(e)}")

        # Process all selected tasks
        results = []
        
        for tid, task in tasks_to_process.items():
            # Skip non-completed tasks only when we're listing all tasks (not when a specific task_id was requested)
            if task_id is None and task.get("status") != "completed":
                continue
            
            # Get pipeline definition to get step info
            pipeline_def = pipeline_registry.get(task["pipeline_id"])
            
            # Create a map of step names to their plugin names from the pipeline definition
            step_plugin_map = {}
            if pipeline_def:
                step_plugin_map = {step.name: step.plugin for step in pipeline_def.steps}
            
            # Get all artifacts directly from the task data
            artifacts = []
            
            # Convert the dictionary of artifacts to a list of ArtifactEntry objects
            for name, info_dict in task.get("artifacts", {}).items():
                artifacts.append(ArtifactEntry(
                    name=name,
                    info=ArtifactInfo(
                        path=info_dict["path"],
                        type=info_dict["type"],
                        size=info_dict["size"]
                    )
                ))

            # Process step progress information
            step_progress_list = []
            raw_steps = task.get("step_progress", {})
            
            for step_name, step_info in raw_steps.items():
                # Convert step artifacts to ArtifactEntry list
                step_artifacts = []
                for artifact_name, artifact_info in step_info.get("artifacts", {}).items():
                    step_artifacts.append(ArtifactEntry(
                        name=artifact_name,
                        info=ArtifactInfo(
                            path=artifact_info["path"],
                            type=artifact_info["type"],
                            size=artifact_info["size"]
                        )
                    ))
                
                # Get plugin name from pipeline definition or fallback to step data
                plugin_name = step_plugin_map.get(step_name, step_info.get("plugin", "unknown"))
                
                # Create StepProgressPayload
                step_progress_list.append(StepProgressPayload(
                    name=step_name,
                    status=step_info.get("status", "unknown"),
                    start_time=step_info.get("start_time"),
                    plugin=plugin_name,
                    end_time=step_info.get("end_time"),
                    error=step_info.get("error"),
                    artifacts=step_artifacts
                ))

            # Format created_at date in a friendly format
            created_at = None
            if "created_at" in task:
                try:
                    # Parse ISO format date
                    dt = datetime.fromisoformat(task["created_at"].replace("Z", "+00:00"))
                    created_at = dt.strftime("%b %d, %Y %H:%M")
                except Exception:
                    # If date parsing fails, use the raw string
                    created_at = task["created_at"]

            # Create a result for this task
            results.append(PipelineResultPayload(
                task_id=tid,
                pipeline_id=task["pipeline_id"],
                artifacts=artifacts,
                status=task["status"],
                steps=step_progress_list,
                params=task.get("params"),
                created_at=created_at,
                error=task.get("error")
            ))

        # If we requested a specific task, ensure we found it
        if task_id and not results:
            raise Exception(f"No results available for task '{task_id}'")
            
        return results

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

    @strawberry.field
    def pipeline_yaml(self, info: Info, id: str) -> Optional[str]:
        container = info.context.container if hasattr(info.context, "container") else DependencyContainer()
        pipeline = container.get_pipeline_registry().get(id)
        if not pipeline:
            return None
        return yaml.dump(pipeline.to_dict(), sort_keys=False)

    @strawberry.field
    def pipelines_yaml(self, info: Info) -> List[PipelineYAML]:
        container = info.context.container if hasattr(info.context, "container") else DependencyContainer()
        pipelines = container.get_pipeline_registry().get_all()
        return [PipelineYAML(id=p.id, yaml=yaml.dump(p.to_dict(), sort_keys=False)) for p in pipelines.values()]

@strawberry.type
class RerunStepResponse:
    """Response for the rerunPipelineStep mutation."""
    success: bool = strawberry.field(description="Indicates whether the step rerun was successfully initiated and completed.")
    message: Optional[str] = strawberry.field(description="An optional message providing details about the success or failure.")
    # Optional: Return the updated PipelineStatus if needed
    # status: Optional[PipelineStatus] = strawberry.field(description="The updated status of the pipeline after the rerun.")

async def rerun_pipeline_step_resolver(task_id: str, step_name: str, info: strawberry.Info) -> RerunStepResponse:
    """Resolver for the rerunPipelineStep mutation."""
    context: GraphQLContext = info.context
    container: DependencyContainer = context.container
    
    logger.info(f"[GraphQL] Received rerun request for task {task_id}, step {step_name}")
    
    try:
        success, error_message = await execute_step_rerun(task_id, step_name, container)
        
        if success:
            logger.info(f"[GraphQL] Rerun successful for task {task_id}, step {step_name}")
            return RerunStepResponse(success=True, message=f"Step '{step_name}' completed successfully.")
        else:
            logger.error(f"[GraphQL] Rerun failed for task {task_id}, step {step_name}: {error_message}")
            return RerunStepResponse(success=False, message=error_message)
            
    except Exception as e:
        logger.exception(f"[GraphQL] Unexpected error during rerun for task {task_id}, step {step_name}")
        return RerunStepResponse(success=False, message=f"An unexpected error occurred: {str(e)}") 