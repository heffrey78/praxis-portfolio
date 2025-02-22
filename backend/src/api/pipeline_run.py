from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List
from uuid import uuid4
import asyncio
import json
import os
from pathlib import Path

from src.core.dependency_container import DependencyContainer
from src.core.context import PraxisContext

router = APIRouter()

class PipelineRunOptions(BaseModel):
    """Configuration options for running a dynamic pipeline."""
    base_pipeline: str = Field(
        ..., 
        description="ID of the base pipeline to run",
        example="youtube_basic"
    )
    url: str = Field(
        ..., 
        description="URL to process (e.g., YouTube video URL)",
        example="https://youtu.be/example"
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
        "gpt-4",
        description="Language model to use for analysis"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "base_pipeline": "youtube_basic",
                "url": "https://youtu.be/example",
                "structuredOverview": True,
                "sections": True,
                "qaGeneration": False,
                "contentSummary": True,
                "sectionSummaries": False,
                "overwriteExisting": False,
                "whisperModel": "tiny",
                "languageModel": "gpt-4"
            }
        }

class PipelineRunResponse(BaseModel):
    """Response model for pipeline run requests."""
    task_id: str = Field(..., description="Unique identifier for the pipeline run task")
    status: str = Field(..., description="Current status of the pipeline run")

class PipelineStatusResponse(BaseModel):
    """Response model for pipeline status requests."""
    id: str = Field(..., description="Short task ID (first 8 characters)")
    full_id: str = Field(..., description="Full task ID (UUID)")
    pipeline_id: str = Field(..., description="ID of the pipeline being run")
    created_at: str = Field(..., description="Task creation timestamp")
    params: Dict[str, Any] = Field(..., description="Pipeline parameters")
    status: str = Field(..., description="Current task status")
    error: Optional[str] = Field(None, description="Error message if task failed")

class ArtifactInfo(BaseModel):
    """Information about a pipeline artifact."""
    path: str = Field(..., description="Relative path to the artifact file")
    type: str = Field(..., description="Type of artifact (json, text, etc.)")
    size: int = Field(..., description="Size of the artifact in bytes")

class PipelineResultResponse(BaseModel):
    """Response model for pipeline results."""
    task_id: str = Field(..., description="Task ID")
    pipeline_id: str = Field(..., description="Pipeline ID")
    artifacts: Dict[str, ArtifactInfo] = Field(..., description="Map of artifact names to their file information")
    status: str = Field(..., description="Current task status")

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

        # Map parameters to pipeline-specific names
        pipeline_params = {
            "video_url": options["url"],  # Map url to video_url for youtube_basic pipeline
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
        context = PraxisContext(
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

    details = task_manager.get_task_details(task_id)
    if not details:
        raise HTTPException(
            status_code=404,
            detail=f"Task '{task_id}' not found"
        )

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
        task_id=details["full_id"],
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

    # Get task directory
    task_dir = task_manager.get_task_dir(task_id)
    if not task_dir.exists():
        raise HTTPException(
            status_code=404,
            detail=f"Task directory not found: {task_id}"
        )

    # Get the file
    file_path = task_dir / artifact_path
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"Artifact file not found: {artifact_path}"
        )
    
    # Ensure the file is within the task directory (prevent directory traversal)
    try:
        file_path.relative_to(task_dir)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid artifact path"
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