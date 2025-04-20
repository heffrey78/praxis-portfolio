from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ConfigDict, field_validator, model_validator
from typing import Dict, Any, Optional, List
from uuid import uuid4
import asyncio
import json
import os
from pathlib import Path

from src.core.dependency_container import DependencyContainer
from src.core.context import PipelineContext
from src.utils.pipeline_logger import log_pipeline_status, log_artifact_creation
from src.logger import get_logger
from src.core.dag_executor import StepProgress
from src.core.pipeline_operations import execute_step_rerun

router = APIRouter()

logger = get_logger()

class PipelineRunOptions(BaseModel):
    """Configuration options for running a dynamic pipeline."""
    base_pipeline: str = Field(
        ..., 
        description="ID of the base pipeline to run",
        json_schema_extra={"example": "youtube_transcribe"}
    )
    url: Optional[str] = Field(
        None, 
        description="Generic URL to process (will be mapped to the appropriate parameter based on pipeline)",
        json_schema_extra={"example": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"}
    )
    video_url: Optional[str] = Field(
        None, 
        description="URL of the YouTube video to process",
        json_schema_extra={"example": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"}
    )
    structuredOverview: bool = Field(
        False,
        description="Generate a structured overview of the content"
    )
    sections: bool = Field(
        False,
        description="Split content into logical sections"
    )
    qaGeneration: bool = Field(
        False,
        description="Generate Q&A pairs from the content"
    )
    contentSummary: bool = Field(
        False,
        description="Generate a summary of the content"
    )
    sectionSummaries: bool = Field(
        False,
        description="Generate summaries for each section"
    )
    overwriteExisting: bool = Field(
        False,
        description="Overwrite existing artifacts if they exist"
    )
    whisperModel: str = Field(
        "tiny",
        description="Whisper model to use for transcription"
    )
    languageModel: str = Field(
        "gpt-4o-mini",
        description="Language model to use for analysis"
    )

    model_config = ConfigDict(
        json_schema_extra = {
            "example": {
                "base_pipeline": "youtube_transcribe",
                "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "structuredOverview": True,
                "sections": True,
                "qaGeneration": False,
                "contentSummary": True,
                "sectionSummaries": False,
                "overwriteExisting": False,
                "whisperModel": "tiny",
                "languageModel": "gpt-4o-mini"
            }
        }
    )
    
    @model_validator(mode='after')
    def normalize_url_parameters(self):
        """
        Normalize URL parameters based on pipeline type.
        
        This validator ensures that pipelines get the proper URL parameter regardless
        of whether the client used 'url' or a specific parameter like 'video_url'.
        """
        pipeline_id = self.base_pipeline
        
        # Handle YouTube pipelines
        if pipeline_id.startswith('youtube_'):
            # If video_url is not provided but url is, copy url to video_url
            if self.video_url is None and self.url is not None:
                self.video_url = self.url
            # If video_url is provided but url isn't, also set url for backward compatibility
            elif self.video_url is not None and self.url is None:
                self.url = self.video_url
            # If neither is provided, raise validation error
            elif self.video_url is None and self.url is None:
                raise ValueError("Either 'url' or 'video_url' must be provided for YouTube pipelines")

        # Special case for test_async pipeline - URL is not actually required
        elif pipeline_id == 'test_async':
            # Default URL if not provided
            if self.url is None:
                self.url = "https://example.com"
        
        # Generic validation for all other pipelines
        elif self.url is None:
            raise ValueError(f"URL parameter is required for pipeline: {pipeline_id}")
            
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
    status: str = Field(..., description="Current status of the step (pending, running, completed, failed)")
    start_time: Optional[float] = Field(None, description="Step start time (Unix timestamp)")
    end_time: Optional[float] = Field(None, description="Step end time (Unix timestamp)")
    error: Optional[str] = Field(None, description="Error message if step failed")
    progress: Optional[float] = Field(None, description="Progress percentage (0-100) if status is running")
    message: Optional[str] = Field(None, description="Current status message")
    artifacts: Dict[str, ArtifactInfo] = Field(default_factory=dict, description="Map of artifact names to their file information")

class PipelineStatusResponse(BaseModel):
    """Response model for pipeline status requests."""
    id: str = Field(..., description="Short task ID (first 8 characters)")
    task_id: str = Field(..., description="Full task ID (UUID)")
    pipeline_id: str = Field(..., description="ID of the pipeline being run")
    created_at: str = Field(..., description="Task creation timestamp")
    params: Dict[str, Any] = Field(..., description="Pipeline parameters")
    status: str = Field(..., description="Current task status")
    error: Optional[str] = Field(None, description="Error message if task failed")
    steps: List[StepStatusResponse] = Field(default_factory=list, description="Status of each step in the pipeline")

class PipelineResultResponse(BaseModel):
    """Response model for pipeline results."""
    task_id: str = Field(..., description="Task ID")
    pipeline_id: str = Field(..., description="Pipeline ID")
    artifacts: Dict[str, ArtifactInfo] = Field(..., description="Map of artifact names to their file information")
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
    description: str = Field(..., description="Description of what the parameter is used for")
    type: str = Field(..., description="Type of the parameter (e.g., string, integer, boolean)")
    default: Optional[Any] = Field(None, description="Default value for the parameter")

class StepConfigResponse(BaseModel):
    """Response model for pipeline step configuration."""
    name: str = Field(..., description="Name of the step")
    plugin: str = Field(..., description="Plugin used for this step")
    depends_on: List[str] = Field(default_factory=list, description="Steps this step depends on")
    fail_on_error: bool = Field(default=True, description="Whether to fail the pipeline if this step fails")

class PipelineDefinitionResponse(BaseModel):
    """Response model for pipeline definition."""
    id: str = Field(..., description="Unique identifier for the pipeline")
    name: str = Field(..., description="Human-readable name of the pipeline")
    description: str = Field(..., description="Description of what the pipeline does")
    params: List[ParamDefinitionResponse] = Field(default_factory=list, description="List of parameter definitions")
    steps: List[StepConfigResponse] = Field(default_factory=list, description="List of step configurations")

class RerunStepRequest(BaseModel):
    """Request model for rerunning a pipeline step."""
    task_id: str = Field(..., description="Full Task ID of the original pipeline run.")
    step_name: str = Field(..., description="Name of the step to rerun.")

class RerunStepResponse(BaseModel):
    """Response model for the rerun step endpoint."""
    success: bool = Field(..., description="Indicates if the rerun command was accepted and started execution.")
    message: str = Field(..., description="Status message.")
    task_id: str = Field(..., description="The task ID for which the step was rerun.")
    step_name: str = Field(..., description="The name of the step that was rerun.")

async def _run_pipeline_in_background(task_id: str, options: Dict[str, Any]) -> None:
    """Execute pipeline in background.
    
    Args:
        task_id: The unique identifier for this pipeline run
        options: Pipeline configuration options
    """
    container = DependencyContainer()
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

        # Set up a progress callback to update step statuses
        def progress_callback(pipeline_id: str, progress: 'StepProgress') -> None:
            logger.info(f"Progress update for pipeline {pipeline_id}, task {task_id}: {progress.step_name} - {progress.status}")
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
            # Use normalized video_url parameter for youtube pipelines
            "video_url": options.get("video_url") or options.get("url"),
            "structured_overview": options["structuredOverview"],
            "sections": options["sections"],
            "qa_generation": options["qaGeneration"],
            "content_summary": options["contentSummary"],
            "section_summaries": options["sectionSummaries"],
            "overwrite_existing": options["overwriteExisting"],
            "whisper_model": options["whisperModel"],
            "language_model": options["languageModel"]
        }

        # Create context with task ID and mapped parameters
        context = PipelineContext(
            task_id=task_id,
            artifact_manager=container.get_artifact_manager()
        )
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

@router.post("/v1/pipelines/run", 
    response_model=PipelineRunResponse,
    summary="Run a dynamic pipeline",
    description="""
    Submit a new pipeline run with the specified configuration options.
    This endpoint accepts pipeline configuration and returns a task ID for tracking.
    The pipeline will run asynchronously in the background.
    """
)
async def run_dynamic_pipeline(
    opts: PipelineRunOptions,
    background_tasks: BackgroundTasks
):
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
    # Get container and services
    container = DependencyContainer()
    pipeline_registry = container.get_pipeline_registry()
    task_manager = container.get_task_manager()

    # Validate pipeline exists
    if not pipeline_registry.get(opts.base_pipeline):
        raise HTTPException(
            status_code=404,
            detail=f"Pipeline '{opts.base_pipeline}' not found"
        )

    # Create task
    task_id = task_manager.create_task(
        pipeline_id=opts.base_pipeline,
        params=opts.model_dump()
    )

    # Schedule background execution
    background_tasks.add_task(
        _run_pipeline_in_background,
        task_id,
        opts.model_dump()
    )

    # Get initial task details
    details = task_manager.get_task_details(task_id)
    if not details:
        raise HTTPException(
            status_code=500,
            detail="Failed to get task details after creation"
        )

    return PipelineRunResponse(
        task_id=task_id,
        status=details["status"]
    )

@router.get("/v1/pipelines/status/{task_id}",
    response_model=PipelineStatusResponse,
    summary="Get pipeline run status",
    description="""
    Get the current status of a pipeline run.
    This endpoint returns detailed information about the task, including its status,
    parameters, and any error messages if the task failed.
    """
)
async def get_pipeline_status(task_id: str):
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
        raise HTTPException(
            status_code=404,
            detail=f"Task '{task_id}' not found"
        )

    # Log step details
    for step in details.get("steps", []):
        logger.info(f"[Pipeline] Step '{step.get('name')}' status: {step.get('status')}")
        if step.get("artifacts"):
            logger.info(f"[Pipeline] Step '{step.get('name')}' artifacts: {len(step.get('artifacts'))}")

    logger.info(f"[Pipeline] Overall status for {task_id}: {details['status']}")
    return PipelineStatusResponse(**details)

@router.get("/v1/pipelines/results/{task_id}",
    response_model=PipelineResultResponse,
    summary="Get pipeline run results",
    description="""
    Get the results and artifacts from a completed pipeline run.
    This endpoint returns information about all artifacts produced by the pipeline.
    """
)
async def get_pipeline_results(task_id: str):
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
        raise HTTPException(
            status_code=404,
            detail=f"Task '{task_id}' not found"
        )

    # Check if task is completed
    if details["status"] != "completed":
        raise HTTPException(
            status_code=400,
            detail=f"Results not available - task status is '{details['status']}'"
        )

    # Get task directory
    task_dir = task_manager.get_task_dir(task_id)
    if not task_dir.exists():
        raise HTTPException(
            status_code=404,
            detail=f"Task directory not found: {task_id}"
        )

    # Collect artifact information
    artifacts = {}
    
    # Process JSON artifacts
    json_dir = task_dir / "json"
    if json_dir.exists():
        for file in json_dir.glob("*.json"):
            name = file.stem  # filename without extension
            artifacts[name] = ArtifactInfo(
                path=str(file.relative_to(task_dir)),
                type="json",
                size=file.stat().st_size
            )
    
    # Process text artifacts
    text_dir = task_dir / "text"
    if text_dir.exists():
        for file in text_dir.glob("*.txt"):
            name = file.stem
            artifacts[name] = ArtifactInfo(
                path=str(file.relative_to(task_dir)),
                type="text",
                size=file.stat().st_size
            )
    
    # Process root directory artifacts
    for file in task_dir.glob("*.{json,txt}"):
        name = file.stem
        artifacts[name] = ArtifactInfo(
            path=str(file.relative_to(task_dir)),
            type=file.suffix.lstrip("."),
            size=file.stat().st_size
        )

    return PipelineResultResponse(
        task_id=details["task_id"],
        pipeline_id=details["pipeline_id"],
        artifacts=artifacts,
        status=details["status"]
    )

@router.get("/v1/pipelines/artifacts/{task_id}/{artifact_path:path}",
    summary="Get pipeline artifact file",
    description="""
    Get the contents of a specific artifact file from a pipeline run.
    The artifact_path should be the relative path returned by the results endpoint.
    """
)
async def get_pipeline_artifact(task_id: str, artifact_path: str):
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
    if not task_dir.exists():
        logger.warning(f"[Pipeline] Task directory not found: {task_id}")
        raise HTTPException(
            status_code=404,
            detail=f"Task directory not found: {task_id}"
        )

    # Get the file
    file_path = task_dir / artifact_path
    if not file_path.exists() or not file_path.is_file():
        logger.warning(f"[Pipeline] Artifact not found: {task_id}/{artifact_path}")
        raise HTTPException(
            status_code=404,
            detail=f"Artifact file not found: {artifact_path}"
        )

    logger.info(f"[Pipeline] Serving artifact: {task_id}/{artifact_path} ({file_path.stat().st_size} bytes)")
    
    # Ensure the file is within the task directory (prevent directory traversal)
    try:
        file_path.relative_to(task_dir)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid artifact path"
        )

    # Log artifact access
    log_artifact_creation(
        task_id=task_id,
        artifact_path=str(file_path.relative_to(task_dir)),
        size=file_path.stat().st_size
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
        ".pdf": "application/pdf"
    }
    media_type = media_types.get(file_path.suffix.lower(), "application/octet-stream")

    return FileResponse(
        path=file_path,
        media_type=media_type,
        filename=file_path.name
    )

@router.get("/v1/pipelines/processed",
    response_model=List[ProcessedPipelineResponse],
    summary="List all processed pipelines",
    description="""
    Get a list of all processed pipelines and their details.
    This endpoint returns information about all pipeline runs, including their status and parameters.
    """
)
async def list_processed_pipelines():
    """
    Get a list of all processed pipelines.
    
    Returns:
        List[ProcessedPipelineResponse]: List of pipeline details
    """
    container = DependencyContainer()
    task_manager = container.get_task_manager()
    
    # Get task history sorted by creation date (newest first)
    tasks = task_manager.get_task_history()
    
    return tasks

@router.get("/v1/pipelines",
    response_model=List[PipelineDefinitionResponse],
    summary="List all available pipelines",
    description="""
    Get a list of all available pipeline definitions.
    This endpoint returns information about all registered pipelines, including their parameters and steps.
    """
)
async def list_pipelines():
    """List all available pipelines."""
    container = DependencyContainer()
    pipeline_registry = container.get_pipeline_registry()
    pipelines = pipeline_registry.get_all()
    
    return [
        PipelineDefinitionResponse(
            id=pipeline.id,
            name=pipeline.name,
            description=pipeline.description,
            params=[ParamDefinitionResponse(**param.to_dict()) for param in pipeline.params],
            steps=[StepConfigResponse(**step.to_dict()) for step in pipeline.steps]
        )
        for pipeline in pipelines.values()
    ]

@router.get("/v1/pipelines/{pipeline_id}",
    response_model=PipelineDefinitionResponse,
    summary="Get pipeline definition",
    description="""
    Get detailed information about a specific pipeline definition.
    This endpoint returns the pipeline's parameters, steps, and other metadata.
    """
)
async def get_pipeline_definition(pipeline_id: str):
    """Get a specific pipeline definition."""
    container = DependencyContainer()
    pipeline_registry = container.get_pipeline_registry()
    pipeline = pipeline_registry.get(pipeline_id)
    
    if not pipeline:
        raise HTTPException(
            status_code=404,
            detail=f"Pipeline '{pipeline_id}' not found"
        )
    
    return PipelineDefinitionResponse(
        id=pipeline.id,
        name=pipeline.name,
        description=pipeline.description,
        params=[ParamDefinitionResponse(**param.to_dict()) for param in pipeline.params],
        steps=[StepConfigResponse(**step.to_dict()) for step in pipeline.steps]
    )

@router.post("/v1/pipelines/rerun-step",
    response_model=RerunStepResponse,
    summary="Rerun a specific step of a pipeline",
    description="""
    Triggers the rerun of a specific step from a previously completed pipeline run.
    This uses existing artifacts from prerequisite steps and overwrites the artifacts
    of the target step. The execution happens asynchronously.
    """
)
async def rerun_pipeline_step_api(
    request: RerunStepRequest,
    background_tasks: BackgroundTasks
):
    """API endpoint to trigger a pipeline step rerun."""
    logger.info(f"[API] Received rerun request for task {request.task_id}, step {request.step_name}")
    container = DependencyContainer()

    # Basic validation (more detailed validation happens in execute_step_rerun)
    task_manager = container.get_task_manager()
    task_details = task_manager.get_task_details(request.task_id)
    if not task_details:
        raise HTTPException(status_code=404, detail=f"Task '{request.task_id}' not found.")

    # Schedule the actual rerun logic in the background
    background_tasks.add_task(execute_step_rerun, request.task_id, request.step_name, container)

    return RerunStepResponse(
        success=True,
        message=f"Rerun requested for step '{request.step_name}' in task '{request.task_id}'. Check status endpoint for progress.",
        task_id=request.task_id,
        step_name=request.step_name
    ) 