"""
End-to-end tests for pipeline execution.

These tests run each pipeline with appropriate inputs and verify
that the expected artifacts are generated.
"""
import pytest
import os
import re
import json
import uuid
import subprocess
import tempfile
from pathlib import Path


def run_command(command, cwd=None, env=None):
    """Run a shell command and return its exit code, stdout, and stderr."""
    if env is None:
        env = {}
    
    # Merge with current environment
    full_env = os.environ.copy()
    full_env.update(env)
    
    # Run the command
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=cwd,
        env=full_env,
        text=True,
    )
    stdout, stderr = process.communicate()
    
    return process.returncode, stdout, stderr


def run_praxis_command(args, cwd=None):
    """Run a praxis command and return its exit code, stdout, and stderr."""
    command = ["pdm", "run", "praxis"]
    command.extend(args)
    
    return run_command(command, cwd)


def is_task_successful(task_id):
    """Check if a task was successful by examining task_history.json."""
    # Use the default artifacts directory
    artifacts_dir = Path("/Users/justinwinter/Projects/praxis/backend/artifacts")
    
    # Read task history
    history_file = artifacts_dir / "task_history.json"
    if not history_file.exists():
        return False
    
    with open(history_file, "r") as f:
        history = json.load(f)
    
    tasks = history.get("tasks", {})
    
    # Try both full ID and short ID
    if task_id in tasks:
        return tasks[task_id]["status"] == "completed"
    
    # Check if any task ID starts with the given ID (for shortened IDs)
    for full_id, task in tasks.items():
        if full_id.startswith(task_id):
            return task["status"] == "completed"
    
    return False


def check_artifact_exists(task_id, artifact_name):
    """Check if an artifact exists for a task."""
    # Use the default artifacts directory
    artifacts_dir = Path("/Users/justinwinter/Projects/praxis/backend/artifacts")
    
    # Check history for artifact path
    history_file = artifacts_dir / "task_history.json"
    if not history_file.exists():
        return False
    
    with open(history_file, "r") as f:
        history = json.load(f)
    
    tasks = history.get("tasks", {})
    
    # Try to find the task with the given ID
    found_task = None
    if task_id in tasks:
        found_task = tasks[task_id]
    else:
        # Check if any task ID starts with the given ID (for shortened IDs)
        for full_id, task in tasks.items():
            if full_id.startswith(task_id):
                found_task = task
                break
    
    if not found_task:
        return False
    
    artifacts = found_task.get("artifacts", {})
    artifact = artifacts.get(artifact_name, {})
    rel_path = artifact.get("path", "")
    
    if not rel_path:
        return False
    
    # Get the full task ID from the found task
    full_task_id = found_task.get("task_id", task_id)
    
    # Check if artifact file exists
    artifact_path = artifacts_dir / full_task_id / rel_path
    return artifact_path.exists()


def create_test_file(temp_dir, filename, content):
    """Create a test file with the given content."""
    file_path = temp_dir / filename
    with open(file_path, "w") as f:
        f.write(content)
    return file_path


@pytest.fixture
def sample_transcript():
    """Return a sample transcript text for testing."""
    return """
    Artificial intelligence is transforming industries globally.
    Machine learning models are becoming increasingly sophisticated.
    Natural language processing allows computers to understand human language.
    Computer vision gives machines the ability to interpret images and video.
    These technologies are converging to create powerful AI systems.
    """


@pytest.fixture
def sample_text_file(temp_dir, sample_transcript):
    """Create a sample text file with transcript content."""
    return create_test_file(temp_dir, "sample_transcript.txt", sample_transcript)


def run_pipeline_and_check_artifacts(pipeline_name, params, expected_artifacts):
    """Run a pipeline and check that the expected artifacts are generated."""
    # Prepare command arguments
    args = ["pipeline", "run", pipeline_name, "--verbose", "--no-interactive"]
    for key, value in params.items():
        args.extend(["--param", f"{key}={value}"])
    
    # Run the command
    exit_code, stdout, stderr = run_praxis_command(args)
    
    # Debug output
    print("\nCommand stdout:", stdout)
    print("\nCommand stderr:", stderr)
    
    # Check that the command succeeded
    assert exit_code == 0, f"Pipeline command failed with stderr: {stderr}"
    
    # Extract task ID from output using the correct pattern
    task_id_match = re.search(r"Task ID: ([a-f0-9-]+)", stdout)
    assert task_id_match, "Could not find task ID in output"
    
    task_id = task_id_match.group(1)
    print(f"\nExtracted task ID: {task_id}")
    
    # Extract artifacts directory
    artifacts_dir_match = re.search(r"Artifacts directory:\s+(.+)$", stdout, re.MULTILINE)
    if artifacts_dir_match:
        artifacts_dir = artifacts_dir_match.group(1).strip()
        print(f"Artifacts directory: {artifacts_dir}")
    
    # Check that task was successful
    assert is_task_successful(task_id), f"Task {task_id} did not complete successfully"
    
    # Check for expected artifacts
    for artifact_name in expected_artifacts:
        assert check_artifact_exists(task_id, artifact_name), f"Artifact {artifact_name} not found"
    
    return task_id


def test_text_analysis_pipeline(temp_dir, sample_transcript):
    """Test the text_analysis pipeline with a text input."""
    # Create artifacts directory
    artifacts_dir = temp_dir / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    
    # Create a task_history.json file
    with open(artifacts_dir / "task_history.json", "w") as f:
        f.write('{"tasks": {}}')
    
    # Run the pipeline with text input
    params = {"transcript": sample_transcript}
    expected_artifacts = ["categories"]  # Update to match actual artifacts
    
    task_id = run_pipeline_and_check_artifacts(
        "text_analysis", 
        params, 
        expected_artifacts
    )
    
    # Additional assertions if needed


def test_text_analysis_pipeline_from_file():
    """Test the text_analysis pipeline with a text file input."""
    # Run the pipeline with the sample text file from assets
    text_file_path = Path(__file__).parent.parent / "assets" / "text.txt"
    
    # Make sure the file exists
    assert text_file_path.exists(), f"Test file does not exist: {text_file_path}"
    
    params = {"transcript": f"@{text_file_path}"}
    expected_artifacts = ["categories"]
    
    task_id = run_pipeline_and_check_artifacts(
        "text_analysis", 
        params, 
        expected_artifacts
    )


@pytest.mark.skip(reason="Requires git repository setup")
def test_commit_message_generation_pipeline():
    """Test the commit_message_generation pipeline."""
    # This pipeline doesn't need input params as it gets git diff automatically
    params = {}
    expected_artifacts = ["commit_message"]
    
    task_id = run_pipeline_and_check_artifacts(
        "commit_message_generation", 
        params, 
        expected_artifacts
    )


def test_local_audio_analysis_pipeline():
    """Test the local_audio_analysis pipeline."""
    # Run the pipeline with the sample audio file from assets
    audio_file_path = Path(__file__).parent.parent / "assets" / "audio.mp3"
    
    # Make sure the file exists
    assert audio_file_path.exists(), f"Test file does not exist: {audio_file_path}"
    
    params = {"file_path": str(audio_file_path)}
    expected_artifacts = ["transcript", "segments", "audio_metadata"]
    
    task_id = run_pipeline_and_check_artifacts(
        "local_audio_analysis", 
        params, 
        expected_artifacts
    )


def test_local_video_transcribe_pipeline():
    """Test the local_video_transcribe pipeline."""
    # Run the pipeline with the sample video file from assets
    video_file_path = Path(__file__).parent.parent / "assets" / "video.mp4"
    
    # Make sure the file exists
    assert video_file_path.exists(), f"Test file does not exist: {video_file_path}"
    
    params = {"file_path": str(video_file_path)}
    expected_artifacts = ["transcript", "segments", "audio_metadata", "video_metadata"]
    
    task_id = run_pipeline_and_check_artifacts(
        "local_video_transcribe", 
        params, 
        expected_artifacts
    )


def test_pdf_full_analysis_pipeline():
    """Test the pdf_full_analysis pipeline with a PDF file input."""
    # Run the pipeline with the sample PDF file from assets
    pdf_file_path = Path(__file__).parent.parent / "assets" / "document.pdf"
    
    # Make sure the file exists
    assert pdf_file_path.exists(), f"Test file does not exist: {pdf_file_path}"
    
    params = {"file_path": str(pdf_file_path)}
    expected_artifacts = ["markdown", "summary"]
    
    task_id = run_pipeline_and_check_artifacts(
        "pdf_full_analysis", 
        params, 
        expected_artifacts
    )


def test_web_scrape_pipeline():
    """Test the web_scrape pipeline."""
    # Use a stable website for testing
    params = {"url": "https://example.com"}
    expected_artifacts = ["text", "metadata", "overview", "chapters"]
    
    task_id = run_pipeline_and_check_artifacts(
        "web_scrape", 
        params, 
        expected_artifacts
    )


def test_rss_feed_basic_pipeline():
    """Test the rss_feed_basic pipeline."""
    # Use stable RSS feed for testing
    params = {"feed_urls": "https://news.ycombinator.com/rss"}
    expected_artifacts = ["feed_items", "multi_feed_metadata"]
    
    task_id = run_pipeline_and_check_artifacts(
        "rss_feed_basic", 
        params, 
        expected_artifacts
    )


def test_youtube_basic_pipeline():
    """Test the youtube_basic pipeline."""
    # Use a short, stable YouTube video for testing
    # Rick Astley's "Never Gonna Give You Up" is a popular and stable test video
    params = {"video_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"}
    
    # We just check if it completes successfully, since the actual file name varies
    # and is saved in the root of the artifacts directory
    task_id = run_pipeline_and_check_artifacts(
        "youtube_basic", 
        params, 
        []
    )


def test_transcript_full_analysis_pipeline():
    """Test the transcript_full_analysis pipeline."""
    # Run the pipeline with the sample text file from assets
    text_file_path = Path(__file__).parent.parent / "assets" / "text.txt"
    
    # Make sure the file exists
    assert text_file_path.exists(), f"Test file does not exist: {text_file_path}"
    
    params = {"file_path": str(text_file_path)}
    expected_artifacts = ["categories", "overview", "summary"]
    
    task_id = run_pipeline_and_check_artifacts(
        "transcript_full_analysis", 
        params, 
        expected_artifacts
    ) 