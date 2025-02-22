import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from src.graphql.pipeline_mutations import Mutation, Query
from src.graphql.pipeline_mutations import (
    PipelineRunInput, PipelineRunPayload, PipelineStatusPayload,
    PipelineResultPayload, ArtifactInfo, ArtifactEntry
)
import json
import uuid
import asyncio
from typing import Set, AsyncGenerator, Any
from src.core.dependency_container import DependencyContainer
from pathlib import Path
from strawberry.types import Info

@pytest.fixture
def temp_artifacts_dir(tmp_path):
    """Create a temporary artifacts directory."""
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir()
    return artifacts_dir

@pytest.fixture
def container(temp_artifacts_dir):
    """Create a container with temporary artifacts directory."""
    container = DependencyContainer({
        "artifacts_dir": str(temp_artifacts_dir)
    })
    return container

@pytest.fixture
async def background_tasks() -> AsyncGenerator[Set[asyncio.Task], None]:
    """Fixture to track and cleanup background tasks."""
    before = asyncio.all_tasks()
    tasks = set()
    yield tasks
    
    # Get tasks created during the test
    after = asyncio.all_tasks()
    new_tasks = after - before
    
    # Add tracked tasks
    new_tasks.update(tasks)
    
    # Cancel any remaining tasks
    for task in new_tasks:
        if not task.done() and not task.cancelled():
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass

async def simulate_pipeline_execution(pipeline_id: str, context: Any) -> None:
    """Simulate a pipeline execution by creating artifacts and updating status."""
    try:
        # Get container from mock_info context
        container = context["info"].context["container"]
        task_manager = container.get_task_manager()
        task_dir = task_manager.get_task_dir(context.task_id)
        
        # Update task to running
        task_manager.update_task_status(context.task_id, "running")
        
        # Create artifact directories
        json_dir = task_dir / "json"
        text_dir = task_dir / "text"
        json_dir.mkdir(parents=True, exist_ok=True)
        text_dir.mkdir(parents=True, exist_ok=True)
        
        # Simulate some work
        await asyncio.sleep(0.1)
        
        # Create artifacts
        (json_dir / "summary.json").write_text(json.dumps({
            "summary": "Test summary",
            "sections": ["Section 1", "Section 2"]
        }))
        (text_dir / "transcript.txt").write_text("Test transcript content")
        
        # Update task to completed
        task_manager.update_task_status(context.task_id, "completed")
    except Exception as e:
        # Get task manager from container to ensure we can set error
        container = context["info"].context["container"]
        task_manager = container.get_task_manager()
        # Ensure any error is properly captured
        task_manager.set_task_error(context.task_id, str(e))
        task_manager.update_task_status(context.task_id, "failed")
        raise

@pytest.fixture
def mock_info(container):
    """Create a mock GraphQL info object with container in context."""
    info = MagicMock(spec=Info)
    info.context = {"container": container}
    return info

@pytest.mark.asyncio
async def test_run_dynamic_pipeline(container, background_tasks, mock_info):
    """Test running a dynamic pipeline through GraphQL."""
    # Mock the pipeline execution
    mock_run_pipeline = AsyncMock()
    
    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline):
        mutation = Mutation()
        
        # Create input
        input_data = PipelineRunInput(
            base_pipeline="youtube_basic",
            url="https://youtu.be/example",
            structured_overview=True,
            sections=True,
            qa_generation=False,
            content_summary=True,
            section_summaries=False,
            overwrite_existing=False,
            whisper_model="tiny",
            language_model="gpt-4"
        )
        
        # Run mutation
        result = await mutation.run_dynamic_pipeline(input_data, mock_info)
        
        # Track and await background task
        task = next(t for t in asyncio.all_tasks() if t != asyncio.current_task())
        background_tasks.add(task)
        await asyncio.wait({task})
        
        # Verify response
        assert isinstance(result, PipelineRunPayload)
        assert result.task_id is not None
        assert result.status == "created"
        
        # Test status query
        query = Query()
        status = query.pipeline_status(result.task_id, mock_info)
        
        # Verify status response
        assert isinstance(status, PipelineStatusPayload)
        assert status.full_id == result.task_id
        assert status.pipeline_id == "youtube_basic"
        assert status.status == "completed"  # Should be completed now
        assert status.error is None

@pytest.mark.asyncio
async def test_run_dynamic_pipeline_invalid_pipeline(mock_info):
    """Test running a dynamic pipeline with an invalid pipeline ID."""
    mutation = Mutation()
    
    # Create input with invalid pipeline
    input_data = PipelineRunInput(
        base_pipeline="nonexistent_pipeline",
        url="https://youtu.be/example",
        structured_overview=True,
        sections=True,
        qa_generation=False,
        content_summary=True,
        section_summaries=False,
        overwrite_existing=False,
        whisper_model="tiny",
        language_model="gpt-4"
    )
    
    # Should raise exception
    with pytest.raises(Exception) as exc_info:
        await mutation.run_dynamic_pipeline(input_data, mock_info)
    assert "not found" in str(exc_info.value).lower()

def test_pipeline_status_not_found(mock_info):
    """Test getting status for a nonexistent task."""
    query = Query()
    
    with pytest.raises(Exception) as exc_info:
        query.pipeline_status("nonexistent", mock_info)
    assert "not found" in str(exc_info.value).lower()

@pytest.mark.asyncio
async def test_pipeline_status_with_short_id(container, background_tasks, mock_info):
    """Test getting status using the short task ID."""
    # Mock the pipeline execution
    mock_run_pipeline = AsyncMock()
    
    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline):
        mutation = Mutation()
        
        # First create a task
        input_data = PipelineRunInput(
            base_pipeline="youtube_basic",
            url="https://youtu.be/example",
            structured_overview=True,
            sections=True,
            qa_generation=False,
            content_summary=True,
            section_summaries=False,
            overwrite_existing=False,
            whisper_model="tiny",
            language_model="gpt-4"
        )
        
        result = await mutation.run_dynamic_pipeline(input_data, mock_info)
        task_id = result.task_id
        
        # Track and await background task
        task = next(t for t in asyncio.all_tasks() if t != asyncio.current_task())
        background_tasks.add(task)
        await asyncio.wait({task})
        
        # Get status using short ID
        query = Query()
        short_id = task_id[:8]
        status = query.pipeline_status(short_id, mock_info)
        
        # Verify status response
        assert status.id == short_id
        assert status.full_id == task_id
        assert status.pipeline_id == "youtube_basic"
        assert status.status == "completed"

@pytest.mark.asyncio
async def test_pipeline_results_success(container, background_tasks, mock_info):
    """Test getting results from a completed pipeline run."""
    # Create a mock pipeline execution that simulates artifact creation
    mock_run_pipeline = AsyncMock(side_effect=simulate_pipeline_execution)
    
    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline):
        mutation = Mutation()
        
        # Create input
        input_data = PipelineRunInput(
            base_pipeline="youtube_basic",
            url="https://youtu.be/example",
            structured_overview=True,
            sections=True,
            qa_generation=False,
            content_summary=True,
            section_summaries=False,
            overwrite_existing=False,
            whisper_model="tiny",
            language_model="gpt-4"
        )
        
        # Run mutation
        result = await mutation.run_dynamic_pipeline(input_data, mock_info)
        assert isinstance(result, PipelineRunPayload)
        task_id = result.task_id
        
        # Track and await background task
        task = next(t for t in asyncio.all_tasks() if t != asyncio.current_task())
        background_tasks.add(task)
        await asyncio.wait({task})
        
        # Wait for task status to update and artifacts to be created
        await asyncio.sleep(0.2)
        
        # Verify task completed successfully
        query = Query()
        status = query.pipeline_status(task_id, mock_info)
        assert status.status == "completed", f"Task failed with error: {status.error}"
        
        # Get results
        results = query.pipeline_results(task_id, mock_info)
        
        # Verify results
        assert isinstance(results, PipelineResultPayload)
        assert results.task_id == task_id
        assert results.pipeline_id == "youtube_basic"
        assert results.status == "completed"
        
        # Verify artifacts
        assert len(results.artifacts) == 2
        
        # Find artifacts by name
        summary_artifact = next((a for a in results.artifacts if a.name == "summary"), None)
        transcript_artifact = next((a for a in results.artifacts if a.name == "transcript"), None)
        
        assert summary_artifact is not None
        assert summary_artifact.info.path == "json/summary.json"
        assert summary_artifact.info.type == "json"
        assert summary_artifact.info.size > 0
        
        assert transcript_artifact is not None
        assert transcript_artifact.info.path == "text/transcript.txt"
        assert transcript_artifact.info.type == "text"
        assert transcript_artifact.info.size > 0

def test_pipeline_results_not_found(mock_info):
    """Test getting results for a nonexistent task."""
    query = Query()
    
    with pytest.raises(Exception) as exc_info:
        query.pipeline_results("nonexistent", mock_info)
    assert "not found" in str(exc_info.value).lower()

@pytest.mark.asyncio
async def test_pipeline_results_not_completed(container, background_tasks, mock_info):
    """Test getting results for a task that hasn't completed."""
    # Mock the pipeline execution
    mock_run_pipeline = AsyncMock()
    
    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline):
        # Create task
        mutation = Mutation()
        input_data = PipelineRunInput(
            base_pipeline="youtube_basic",
            url="https://youtu.be/example",
            structured_overview=True,
            sections=True,
            qa_generation=False,
            content_summary=True,
            section_summaries=False,
            overwrite_existing=False,
            whisper_model="tiny",
            language_model="gpt-4"
        )
        
        result = await mutation.run_dynamic_pipeline(input_data, mock_info)
        task_id = result.task_id
        
        # Track background task but don't await it
        task = next(t for t in asyncio.all_tasks() if t != asyncio.current_task())
        background_tasks.add(task)
        
        # Try to get results while task is still in "created" state
        query = Query()
        with pytest.raises(Exception) as exc_info:
            query.pipeline_results(task_id, mock_info)
        assert "not available" in str(exc_info.value).lower()

@pytest.mark.asyncio
async def test_pipeline_results_artifact_error(container, background_tasks, mock_info):
    """Test handling of artifact errors."""
    # Create a mock pipeline execution that fails
    async def failed_execution(pipeline_id: str, context: Any) -> None:
        task_manager = container.get_task_manager()
        task_dir = task_manager.get_task_dir(context.task_id)
        
        # Update task to running
        task_manager.update_task_status(context.task_id, "running")
        await asyncio.sleep(0.1)
        
        # Simulate a failure
        error_msg = "Pipeline execution failed"
        task_manager.set_task_error(context.task_id, error_msg)
        raise Exception(error_msg)

    mock_run_pipeline = AsyncMock(side_effect=failed_execution)
    
    with patch("src.core.orchestrator.PipelineOrchestrator.run_pipeline", mock_run_pipeline):
        mutation = Mutation()
        
        # Create input
        input_data = PipelineRunInput(
            base_pipeline="youtube_basic",
            url="https://youtu.be/example",
            structured_overview=True,
            sections=True,
            qa_generation=False,
            content_summary=True,
            section_summaries=False,
            overwrite_existing=False,
            whisper_model="tiny",
            language_model="gpt-4"
        )
        
        # Run mutation
        result = await mutation.run_dynamic_pipeline(input_data, mock_info)
        task_id = result.task_id
        
        # Track and await background task
        task = next(t for t in asyncio.all_tasks() if t != asyncio.current_task())
        background_tasks.add(task)
        try:
            await asyncio.wait({task})
        except Exception:
            pass  # Ignore the expected pipeline failure
        
        # Wait for task status to update
        await asyncio.sleep(0.2)
        
        # Verify task status shows failure
        query = Query()
        status = query.pipeline_status(task_id, mock_info)
        assert status.status == "failed"
        assert status.error == "Pipeline execution failed"
        
        # Verify results endpoint raises appropriate error
        with pytest.raises(Exception) as exc_info:
            query.pipeline_results(task_id, mock_info)
        assert "not available" in str(exc_info.value).lower()
        assert status.status in str(exc_info.value).lower() 