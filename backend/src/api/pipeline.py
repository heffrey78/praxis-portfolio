from typing import Any, Dict, List, Optional, cast

import yaml
from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.core.async_utils import AsyncFileOps
from src.core.context import PipelineContext
from src.core.dag_executor import StepProgress
from src.core.dependency_container import DependencyContainer
from src.core.pipeline_definition import ParamDefinition
from src.core.pipeline_operations import execute_step_rerun
from src.core.step_config import StepConfig
from src.logger import get_logger
from src.utils.pipeline_logger import log_artifact_creation

router = APIRouter()

logger = get_logger()


class PipelineRunOptions(BaseModel):
    """Configuration options for running a dynamic pipeline."""

    base_pipeline: str = Field(
        ...,
        description="ID of the base pipeline to run",
        json_schema_extra={"example": "web_scrape"},
    )
    url: Optional[str] = Field(
        None,
        description="Generic URL to process (will be mapped to the appropriate parameter based on pipeline)",
        json_schema_extra={"example": "https://example.com/content"},
    )
    structuredOverview: bool = Field(
        False, description="Generate a structured overview of the content"
    )
    sections: bool = Field(False, description="Split content into logical sections")
    contentSummary: bool = Field(False, description="Generate a summary of the content")
    overwriteExisting: bool = Field(
        False, description="Overwrite existing artifacts if they exist"
    )
    languageModel: str = Field(
        "gpt-4.1-nano", description="Language model to use for analysis"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "base_pipeline": "web_scrape",
                "url": "https://example.com/content",
                "structuredOverview": True,
                "sections": True,
                "contentSummary": True,
                "overwriteExisting": False,
                "languageModel": "gpt-4.1-nano",
            }
        }
    )

    @model_validator(mode="after")
    def normalize_url_parameters(self) -> "PipelineRunOptions":
        """
        Normalize URL parameters based on pipeline type.

        This validator ensures that pipelines get the proper URL parameter regardless
        of whether the client used different URL parameter names.
        """

        # URL is already set, no special handling needed

        return self


class PipelineRunResponse(BaseModel):
    """Response model for pipeline run requests."""

    task_id: str = Field(..., description="Unique identifier for the pipeline run task")
    status: str = Field(..., description="Current status of the pipeline run")


class ArtifactInfo(BaseModel):
    """Information about a pipeline artifact."""

    path: str = Field(..., description="Relative path to the artifact file")
    type: str = Field(..., description="Type of artifact (json, text, etc.)")
    size: int = Field(..., description="Size of the artifact in bytes")


class StepStatusResponse(BaseModel):
    """Response model for pipeline step status."""

    name: str = Field(..., description="Name of the step")
    plugin: str = Field(..., description="Plugin used for this step")
    status: str = Field(
        ...,
        description="Current status of the step (pending, running, completed, failed)",
    )
    start_time: Optional[float] = Field(
        None, description="Step start time (Unix timestamp)"
    )
    end_time: Optional[float] = Field(
        None, description="Step end time (Unix timestamp)"
    )
    error: Optional[str] = Field(None, description="Error message if step failed")
    progress: Optional[float] = Field(
        None, description="Progress percentage (0-100) if status is running"
    )
    message: Optional[str] = Field(None, description="Current status message")
    artifacts: Dict[str, ArtifactInfo] = Field(
        default_factory=dict,
        description="Map of artifact names to their file information",
    )


class PipelineStatusResponse(BaseModel):
    """Response model for pipeline status requests."""

    id: str = Field(..., description="Short task ID (first 8 characters)")
    task_id: str = Field(..., description="Full task ID (UUID)")
    pipeline_id: str = Field(..., description="ID of the pipeline being run")
    created_at: str = Field(..., description="Task creation timestamp")
    params: Dict[str, Any] = Field(..., description="Pipeline parameters")
    status: str = Field(..., description="Current task status")
    error: Optional[str] = Field(None, description="Error message if task failed")
    steps: List[StepStatusResponse] = Field(
        default_factory=list, description="Status of each step in the pipeline"
    )


class PipelineResultResponse(BaseModel):
    """Response model for pipeline results."""

    task_id: str = Field(..., description="Task ID")
    pipeline_id: str = Field(..., description="Pipeline ID")
    artifacts: Dict[str, ArtifactInfo] = Field(
        ..., description="Map of artifact names to their file information"
    )
    status: str = Field(..., description="Current task status")


class ProcessedPipelineResponse(BaseModel):
    """Response model for a processed pipeline."""

    id: str = Field(..., description="Short task ID (first 8 characters)")
    task_id: str = Field(..., description="Full task ID (UUID)")
    pipeline_id: str = Field(..., description="ID of the pipeline")
    created_at: str = Field(..., description="Task creation timestamp")
    params: Dict[str, Any] = Field(..., description="Pipeline parameters")
    status: str = Field(..., description="Current task status")
    error: Optional[str] = Field(None, description="Error message if task failed")


class ParamDefinitionResponse(BaseModel):
    """Response model for pipeline parameter definition."""

    name: str = Field(..., description="Name of the parameter")
    required: bool = Field(..., description="Whether the parameter is required")
    description: str = Field(
        ..., description="Description of what the parameter is used for"
    )
    type: str = Field(
        ..., description="Type of the parameter (e.g., string, integer, boolean)"
    )
    default: Optional[Any] = Field(None, description="Default value for the parameter")


class StepConfigResponse(BaseModel):
    """Response model for pipeline step configuration."""

    name: str = Field(..., description="Name of the step")
    plugin: str = Field(..., description="Plugin used for this step")
    depends_on: List[str] = Field(
        default_factory=list, description="Steps this step depends on"
    )
    fail_on_error: bool = Field(
        default=True, description="Whether to fail the pipeline if this step fails"
    )


class PipelineDefinitionResponse(BaseModel):
    """Response model for pipeline definition."""

    id: str = Field(..., description="Unique identifier for the pipeline")
    name: str = Field(..., description="Human-readable name of the pipeline")
    description: str = Field(..., description="Description of what the pipeline does")
    params: List[ParamDefinitionResponse] = Field(
        default_factory=list, description="List of parameter definitions"
    )
    steps: List[StepConfigResponse] = Field(
        default_factory=list, description="List of step configurations"
    )


class PipelineYAMLResponse(BaseModel):
    id: str
    yaml: str


class RerunStepRequest(BaseModel):
    """Request model for rerunning a pipeline step."""

    task_id: str = Field(..., description="Full Task ID of the original pipeline run.")
    step_name: str = Field(..., description="Name of the step to rerun.")


class RerunStepResponse(BaseModel):
    """Response model for the rerun step endpoint."""

    success: bool = Field(
        ...,
        description="Indicates if the rerun command was accepted and started execution.",
    )
    message: str = Field(..., description="Status message.")
    task_id: str = Field(..., description="The task ID for which the step was rerun.")
    step_name: str = Field(..., description="The name of the step that was rerun.")


async def _run_pipeline_in_background(
    task_id: str,
    pipeline_id: str,
    pipeline_params: Dict[str, Any],
    container: DependencyContainer,
) -> None:
    """Execute pipeline in background (Assumes params are already validated)."""
    # Container is already passed in
    # container = DependencyContainer()
    pipeline_registry = container.get_pipeline_registry()
    orchestrator = container.get_orchestrator()
    task_manager = container.get_task_manager()

    try:
        # Pipeline should already exist (validated in endpoint)
        pipeline = pipeline_registry.get(pipeline_id)
        if not pipeline:  # Should not happen if validated before
            raise ValueError(f"Pipeline {pipeline_id} not found despite prior check.")

        # Callback setup
        def progress_callback(pid: str, progress: StepProgress) -> None:
            task_manager.update_step_progress(
                task_id=task_id,
                step_name=progress.step_name,
                status=progress.status.value,  # Use value
                error=str(progress.error) if progress.error else None,
                start_time=progress.start_time,
                end_time=progress.end_time,
                # plugin=progress.plugin_name # Assuming StepProgress has plugin name
            )

        orchestrator.set_progress_callback(progress_callback)

        # Create context - uses validated params
        type_registry = (
            container.get_type_registry()
            if hasattr(container, "get_type_registry")
            else None
        )
        context = PipelineContext(
            task_id=task_id,
            artifact_manager=container.get_artifact_manager(),
            type_registry=type_registry,
        )
        context.update(pipeline_params)  # Update with validated params
        # Set the container in the context for plugins that need it
        context.set_container(container)

        # Add provider/model if present in params (passed through validation)
        provider_id = pipeline_params.get("provider")
        model_id = pipeline_params.get("language_model")
        service_registry = container.get_service_registry()
        try:
            provider = service_registry.get_chat_provider(provider_id)
            context.set_provider(provider, model_id)
        except Exception as e:
            logger.warning(
                f"Could not set provider '{provider_id}' / model '{model_id}' during background run: {e}"
            )
            # Optionally set default provider

        # Update task status to running
        task_manager.update_task_status(task_id, "running")

        # Run pipeline
        await orchestrator.run_pipeline(pipeline.id, context)
        task_manager.update_task_status(task_id, "completed")

    except Exception as e:
        logger.error(
            f"Background pipeline run failed for task {task_id}: {e}", exc_info=True
        )
        # Ensure error message is properly recorded
        error_message = f"{type(e).__name__}: {str(e)}"
        task_manager.set_task_error(task_id, error_message)
        task_manager.update_task_status(task_id, "failed")
    finally:
        orchestrator.set_progress_callback(None)  # Clear callback


@router.post(
    "/v1/pipelines/run",
    response_model=PipelineRunResponse,
    summary="Run a dynamic pipeline",
    description="""
    Submit a new pipeline run with the specified configuration options.
    This endpoint accepts pipeline configuration and returns a task ID for tracking.
    The pipeline will run asynchronously in the background.
    """,
)
async def run_pipeline(
    opts: PipelineRunOptions, background_tasks: BackgroundTasks
) -> PipelineRunResponse:
    """
    Submit a new pipeline run with the specified options.

    Args:
        opts (PipelineRunOptions): The pipeline configuration options
        background_tasks (BackgroundTasks): FastAPI background tasks handler

    Returns:
        PipelineRunResponse: Contains task_id and initial status

    Raises:
        HTTPException: If the base pipeline is not found
    """
    container = DependencyContainer()
    pipeline_registry = container.get_pipeline_registry()
    task_manager = container.get_task_manager()
    orchestrator = container.get_orchestrator()  # Get orchestrator for validation

    # Validate pipeline exists
    pipeline = pipeline_registry.get(opts.base_pipeline)
    if not pipeline:
        raise HTTPException(
            status_code=404, detail=f"Pipeline '{opts.base_pipeline}' not found"
        )

    # --- Moved Parameter Mapping & Validation ---
    try:
        # Map API options to pipeline parameters
        # This logic might need refinement based on how pipelines expect params
        options = opts.model_dump()
        pipeline_params: Dict[str, Any] = {
            "url": options.get("url"),
            "structured_overview": options["structuredOverview"],
            "sections": options["sections"],
            "content_summary": options["contentSummary"],
            "overwrite_existing": options["overwriteExisting"],
            "language_model": options["languageModel"],
        }
        # Remove None values
        pipeline_params = {k: v for k, v in pipeline_params.items() if v is not None}
        if pipeline.id.startswith("local_") and options.get("url"):
            url = options["url"]
            file_path = url.replace("file://", "") if url.startswith("file://") else url
            pipeline_params["file_path"] = file_path

        if "params" in options and isinstance(options["params"], dict):
            pipeline_params.update(cast(Dict[str, Any], options["params"]))

        # Create a *temporary* context just for validation
        type_registry = (
            container.get_type_registry()
            if hasattr(container, "get_type_registry")
            else None
        )
        validation_context = PipelineContext(
            task_id="_validation_",
            artifact_manager=container.get_artifact_manager(),
            type_registry=type_registry,
        )
        validation_context.update(pipeline_params)

        # Validate parameters using orchestrator's method
        orchestrator.validate_params(validation_context, pipeline)
        logger.info(f"Parameters validated successfully for pipeline {pipeline.id}")

    except ValueError as e:
        # If validation fails, raise HTTPException
        logger.error(f"Parameter validation failed for pipeline {pipeline.id}: {e}")
        raise HTTPException(
            status_code=422, detail=f"Parameter validation failed: {str(e)}"
        ) from e
    except Exception as e:
        # Catch other potential errors during param mapping/validation
        logger.error(
            f"Unexpected error during pre-run validation for pipeline {pipeline.id}: {e}",
            exc_info=True,
        )
        raise HTTPException(
            status_code=500, detail=f"Internal server error during validation: {str(e)}"
        ) from e
    # --- End Moved Validation ---

    # Create task *after* validation
    task_id = task_manager.create_task(
        pipeline_id=opts.base_pipeline,
        params=pipeline_params,  # Pass the validated & mapped params
    )

    # Schedule background execution with validated params
    background_tasks.add_task(
        _run_pipeline_in_background,
        task_id,
        pipeline.id,  # Pass pipeline_id
        pipeline_params,  # Pass validated params
        container,  # Pass container instance
    )

    # Get initial task details
    details = task_manager.get_task_details(task_id)
    if not details:
        # This case should be rare if task creation succeeded
        logger.error(
            f"Failed to retrieve task details immediately after creation for task {task_id}"
        )
        raise HTTPException(
            status_code=500, detail="Failed to get task details after creation"
        )

    return PipelineRunResponse(task_id=task_id, status=details["status"])


@router.get(
    "/v1/pipelines/status/{task_id}",
    response_model=PipelineStatusResponse,
    summary="Get pipeline run status",
    description="""
    Get the current status of a pipeline run.
    This endpoint returns detailed information about the task, including its status,
    parameters, and any error messages if the task failed.
    """,
)
async def get_pipeline_status(task_id: str) -> PipelineStatusResponse:
    """
    Get the status of a pipeline run.

    Args:
        task_id: The ID of the task to check (can be full UUID or first 8 characters)

    Returns:
        PipelineStatusResponse: Contains task details and status

    Raises:
        HTTPException: If the task is not found
    """
    container = DependencyContainer()
    task_manager = container.get_task_manager()

    logger.info(f"[Pipeline] Getting status for task: {task_id}")
    details = task_manager.get_task_details(task_id)

    if not details:
        logger.warning(f"[Pipeline] Task not found: {task_id}")
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found")

    # Log step details
    for step in details.get("steps", []):
        logger.info(
            f"[Pipeline] Step '{step.get('name')}' status: {step.get('status')}"
        )
        if step.get("artifacts"):
            logger.info(
                f"[Pipeline] Step '{step.get('name')}' artifacts: {len(step.get('artifacts'))}"
            )

    logger.info(f"[Pipeline] Overall status for {task_id}: {details['status']}")

    # Convert details to PipelineStatusResponse properly
    steps: List[StepStatusResponse] = []
    for step_detail in details.get("steps", []):
        step_artifacts: Dict[str, ArtifactInfo] = {}
        for artifact_name, artifact_info in step_detail.get("artifacts", {}).items():
            if isinstance(artifact_info, dict):
                step_artifacts[artifact_name] = ArtifactInfo(
                    path=artifact_info.get("path", ""),
                    type=artifact_info.get("type", "unknown"),
                    size=artifact_info.get("size", 0),
                )

        steps.append(
            StepStatusResponse(
                name=step_detail.get("name", ""),
                plugin=step_detail.get("plugin", ""),
                status=step_detail.get("status", "unknown"),
                start_time=step_detail.get("start_time"),
                end_time=step_detail.get("end_time"),
                error=step_detail.get("error"),
                progress=step_detail.get("progress"),
                message=step_detail.get("message"),
                artifacts=step_artifacts,
            )
        )

    return PipelineStatusResponse(
        id=details.get("id", ""),
        task_id=details.get("task_id", ""),
        pipeline_id=details.get("pipeline_id", ""),
        created_at=details.get("created_at", ""),
        params=details.get("params", {}),
        status=details.get("status", "unknown"),
        error=details.get("error"),
        steps=steps,
    )


@router.get(
    "/v1/pipelines/results/{task_id}",
    response_model=PipelineResultResponse,
    summary="Get pipeline run results",
    description="""
    Get the results and artifacts from a completed pipeline run.
    This endpoint returns information about all artifacts produced by the pipeline.
    """,
)
async def get_pipeline_results(task_id: str) -> PipelineResultResponse:
    """
    Get the results of a pipeline run.

    Args:
        task_id: The ID of the task to get results for

    Returns:
        PipelineResultResponse: Contains task details and artifact information

    Raises:
        HTTPException: If the task is not found or results are not available
    """
    container = DependencyContainer()
    task_manager = container.get_task_manager()

    # Get task details
    details = task_manager.get_task_details(task_id)
    if not details:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found")

    # Check if task is completed
    if details["status"] != "completed":
        raise HTTPException(
            status_code=400,
            detail=f"Results not available - task status is '{details['status']}'",
        )

    # Get task directory
    task_dir = task_manager.get_task_dir(task_id)
    if not await AsyncFileOps.exists(task_dir):
        raise HTTPException(
            status_code=404, detail=f"Task directory not found: {task_id}"
        )

    # Collect artifact information
    artifacts: Dict[str, ArtifactInfo] = {}

    # Process JSON artifacts
    json_dir = task_dir / "json"
    if await AsyncFileOps.exists(json_dir):
        json_files = await AsyncFileOps.glob(str(json_dir / "*.json"))
        for file in json_files:
            name = file.stem  # filename without extension
            stat = await AsyncFileOps.stat(file)
            artifacts[name] = ArtifactInfo(
                path=str(file.relative_to(task_dir)),
                type="json",
                size=stat.st_size,
            )

    # Process text artifacts
    text_dir = task_dir / "text"
    if await AsyncFileOps.exists(text_dir):
        text_files = await AsyncFileOps.glob(str(text_dir / "*.txt"))
        for file in text_files:
            name = file.stem
            stat = await AsyncFileOps.stat(file)
            artifacts[name] = ArtifactInfo(
                path=str(file.relative_to(task_dir)),
                type="text",
                size=stat.st_size,
            )

    # Process root directory artifacts
    json_files = await AsyncFileOps.glob(str(task_dir / "*.json"))
    txt_files = await AsyncFileOps.glob(str(task_dir / "*.txt"))
    for file in json_files + txt_files:
        name = file.stem
        stat = await AsyncFileOps.stat(file)
        artifacts[name] = ArtifactInfo(
            path=str(file.relative_to(task_dir)),
            type=file.suffix.lstrip("."),
            size=stat.st_size,
        )

    return PipelineResultResponse(
        task_id=details["task_id"],
        pipeline_id=details["pipeline_id"],
        artifacts=artifacts,
        status=details["status"],
    )


@router.get(
    "/v1/pipelines/artifacts/{task_id}/{artifact_path:path}",
    summary="Get pipeline artifact file",
    description="""
    Get the contents of a specific artifact file from a pipeline run.
    The artifact_path should be the relative path returned by the results endpoint.
    """,
)
async def get_pipeline_artifact(task_id: str, artifact_path: str) -> FileResponse:
    """
    Get the contents of a specific artifact file.

    Args:
        task_id: The ID of the task
        artifact_path: Relative path to the artifact file

    Returns:
        FileResponse: The artifact file contents

    Raises:
        HTTPException: If the task or file is not found
    """
    container = DependencyContainer()
    task_manager = container.get_task_manager()

    logger.info(f"[Pipeline] Requesting artifact: {task_id}/{artifact_path}")

    # Get task directory
    task_dir = task_manager.get_task_dir(task_id)
    if not await AsyncFileOps.exists(task_dir):
        logger.warning(f"[Pipeline] Task directory not found: {task_id}")
        raise HTTPException(
            status_code=404, detail=f"Task directory not found: {task_id}"
        )

    # Get the file
    file_path = task_dir / artifact_path
    exists = await AsyncFileOps.exists(file_path)
    is_file = await AsyncFileOps.is_file(file_path) if exists else False

    if not exists or not is_file:
        logger.warning(f"[Pipeline] Artifact not found: {task_id}/{artifact_path}")
        raise HTTPException(
            status_code=404, detail=f"Artifact file not found: {artifact_path}"
        )

    stat = await AsyncFileOps.stat(file_path)
    logger.info(
        f"[Pipeline] Serving artifact: {task_id}/{artifact_path} ({stat.st_size} bytes)"
    )

    # Ensure the file is within the task directory (prevent directory traversal)
    try:
        file_path.relative_to(task_dir)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid artifact path") from None

    # Log artifact access
    log_artifact_creation(
        task_id=task_id,
        artifact_path=str(file_path.relative_to(task_dir)),
        size=stat.st_size,
    )

    # Determine media type based on file extension
    media_types = {
        ".json": "application/json",
        ".txt": "text/plain",
        ".md": "text/markdown",
        ".csv": "text/csv",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".pdf": "application/pdf",
    }
    media_type = media_types.get(file_path.suffix.lower(), "application/octet-stream")

    return FileResponse(path=file_path, media_type=media_type, filename=file_path.name)


@router.get(
    "/v1/pipelines/processed",
    response_model=List[ProcessedPipelineResponse],
    summary="List all processed pipelines",
    description="""
    Get a list of all processed pipelines and their details.
    This endpoint returns information about all pipeline runs, including their status and parameters.
    """,
)
async def list_processed_pipelines() -> List[ProcessedPipelineResponse]:
    """
    Get a list of all processed pipelines.

    Returns:
        List[ProcessedPipelineResponse]: List of pipeline details
    """
    container = DependencyContainer()
    task_manager = container.get_task_manager()

    # Get task history sorted by creation date (newest first)
    tasks = task_manager.get_task_history()

    # Convert tasks to ProcessedPipelineResponse objects
    response_tasks: List[ProcessedPipelineResponse] = []
    for task in tasks:
        response_tasks.append(
            ProcessedPipelineResponse(
                id=task.get("id", ""),
                task_id=task.get("task_id", ""),
                pipeline_id=task.get("pipeline_id", ""),
                created_at=task.get("created_at", ""),
                params=task.get("params", {}),
                status=task.get("status", "unknown"),
                error=task.get("error"),
            )
        )
    return response_tasks


@router.get(
    "/v1/pipelines",
    response_model=List[PipelineDefinitionResponse],
    summary="List all available pipelines",
    description="""
    Get a list of all available pipeline definitions.
    This endpoint returns information about all registered pipelines, including their parameters and steps.
    """,
)
async def list_pipelines() -> List[PipelineDefinitionResponse]:
    """List all available pipelines."""
    container = DependencyContainer()
    pipeline_registry = container.get_pipeline_registry()
    pipelines = pipeline_registry.get_all()

    # Helper function to convert StepConfig to dict
    def step_config_to_dict(step: StepConfig) -> Dict[str, Any]:
        return {
            "name": step.name,
            "plugin": step.plugin,
            "depends_on": step.depends_on,
            "fail_on_error": step.fail_on_error
            if step.fail_on_error is not None
            else True,
        }

    # Helper function to convert ParamDefinition to dict
    def param_to_dict(param: ParamDefinition) -> Dict[str, Any]:
        return {
            "name": param.name,
            "required": param.required,
            "description": param.description,
            "type": param.type,
        }

    return [
        PipelineDefinitionResponse(
            id=pipeline.id,
            name=pipeline.name,
            description=pipeline.description,
            params=[
                ParamDefinitionResponse(**param_to_dict(param))
                for param in pipeline.params
            ],
            steps=[
                StepConfigResponse(**step_config_to_dict(step))
                for step in pipeline.steps
            ],
        )
        for pipeline in pipelines.values()
    ]


@router.get("/v1/pipelines/yaml", response_model=List[PipelineYAMLResponse])
async def list_pipeline_yaml() -> List[PipelineYAMLResponse]:
    container = DependencyContainer()
    pipelines = container.get_pipeline_registry().get_all()
    return [
        PipelineYAMLResponse(id=p.id, yaml=yaml.dump(p.to_dict(), sort_keys=False))
        for p in pipelines.values()
    ]


@router.get(
    "/v1/pipelines/{pipeline_id}",
    response_model=PipelineDefinitionResponse,
    summary="Get pipeline definition",
    description="""
    Get detailed information about a specific pipeline definition.
    This endpoint returns the pipeline's parameters, steps, and other metadata.
    """,
)
async def get_pipeline_definition(pipeline_id: str) -> PipelineDefinitionResponse:
    """Get a specific pipeline definition."""
    container = DependencyContainer()
    pipeline_registry = container.get_pipeline_registry()
    pipeline = pipeline_registry.get(pipeline_id)

    if not pipeline:
        raise HTTPException(
            status_code=404, detail=f"Pipeline '{pipeline_id}' not found"
        )

    # Helper function to convert StepConfig to dict
    def step_config_to_dict(step: StepConfig) -> Dict[str, Any]:
        return {
            "name": step.name,
            "plugin": step.plugin,
            "depends_on": step.depends_on,
            "fail_on_error": step.fail_on_error
            if step.fail_on_error is not None
            else True,
        }

    # Helper function to convert ParamDefinition to dict
    def param_to_dict(param: ParamDefinition) -> Dict[str, Any]:
        return {
            "name": param.name,
            "required": param.required,
            "description": param.description,
            "type": param.type,
        }

    return PipelineDefinitionResponse(
        id=pipeline.id,
        name=pipeline.name,
        description=pipeline.description,
        params=[
            ParamDefinitionResponse(**param_to_dict(param)) for param in pipeline.params
        ],
        steps=[
            StepConfigResponse(**step_config_to_dict(step)) for step in pipeline.steps
        ],
    )


@router.get("/v1/pipelines/{pipeline_id}/yaml", response_model=PipelineYAMLResponse)
async def get_pipeline_yaml(pipeline_id: str) -> PipelineYAMLResponse:
    container = DependencyContainer()
    pipeline = container.get_pipeline_registry().get(pipeline_id)
    if not pipeline:
        raise HTTPException(
            status_code=404, detail=f"Pipeline '{pipeline_id}' not found"
        )
    return PipelineYAMLResponse(
        id=pipeline.id, yaml=yaml.dump(pipeline.to_dict(), sort_keys=False)
    )


@router.post(
    "/v1/pipelines/rerun-step",
    response_model=RerunStepResponse,
    summary="Rerun a specific step of a pipeline",
    description="""
    Triggers the rerun of a specific step from a previously completed pipeline run.
    This uses existing artifacts from prerequisite steps and overwrites the artifacts
    of the target step. The execution happens asynchronously.
    """,
)
async def rerun_pipeline_step_api(
    request: RerunStepRequest, background_tasks: BackgroundTasks
) -> RerunStepResponse:
    """API endpoint to trigger a pipeline step rerun."""
    logger.info(
        f"[API] Received rerun request for task {request.task_id}, step {request.step_name}"
    )
    container = DependencyContainer()

    # Basic validation (more detailed validation happens in execute_step_rerun)
    task_manager = container.get_task_manager()
    task_details = task_manager.get_task_details(request.task_id)
    if not task_details:
        raise HTTPException(
            status_code=404, detail=f"Task '{request.task_id}' not found."
        )

    # Schedule the actual rerun logic in the background
    background_tasks.add_task(
        execute_step_rerun, request.task_id, request.step_name, container
    )

    return RerunStepResponse(
        success=True,
        message=f"Rerun requested for step '{request.step_name}' in task '{request.task_id}'. Check status endpoint for progress.",
        task_id=request.task_id,
        step_name=request.step_name,
    )
