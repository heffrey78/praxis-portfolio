from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional
from uuid import uuid4
import asyncio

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
            return

        # Create context with task ID and options
        context = PraxisContext(
            task_id=task_id,
            artifact_manager=container.get_artifact_manager()
        )
        context.update(options)

        # Run pipeline
        await orchestrator.run_pipeline(pipeline.id, context)
    except Exception as e:
        task_manager.set_task_error(task_id, str(e))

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