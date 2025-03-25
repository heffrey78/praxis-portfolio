"""
Tests for pipeline commands
"""
import pytest
import re
import json
import os
import subprocess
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


def run_praxis_command(args, artifacts_dir=None, cwd=None):
    """Run a praxis command and return its exit code, stdout, and stderr."""
    command = ["pdm", "run", "praxis"]
    command.extend(args)
    
    env = {}
    if artifacts_dir:
        env["PRAXIS_ARTIFACTS_DIR"] = str(artifacts_dir)
    
    return run_command(command, cwd, env)


def is_task_successful(task_id, artifacts_dir):
    """Check if a task was successful by examining task_history.json."""
    # Read task history
    history_file = artifacts_dir / "task_history.json"
    if not history_file.exists():
        return False
    
    with open(history_file, "r") as f:
        history = json.load(f)
    
    tasks = history.get("tasks", {})
    if task_id not in tasks:
        return False
    
    return tasks[task_id]["status"] == "completed"


def check_artifact_exists(task_id, artifact_name, artifacts_dir):
    """Check if an artifact exists for a task."""
    # Check history for artifact path
    history_file = artifacts_dir / "task_history.json"
    if not history_file.exists():
        return False
    
    with open(history_file, "r") as f:
        history = json.load(f)
    
    tasks = history.get("tasks", {})
    task = tasks.get(task_id, {})
    artifacts = task.get("artifacts", {})
    artifact = artifacts.get(artifact_name, {})
    rel_path = artifact.get("path", "")
    
    if not rel_path:
        return False
    
    # Check if artifact file exists
    artifact_path = artifacts_dir / task_id / rel_path
    return artifact_path.exists()


def test_pipeline_list(temp_dir):
    """Test the pipeline list command."""
    # Create artifacts directory
    artifacts_dir = temp_dir / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    
    # Create a task_history.json file
    with open(artifacts_dir / "task_history.json", "w") as f:
        f.write('{"tasks": {}}')
    
    # Run the command
    exit_code, stdout, stderr = run_praxis_command(
        ["pipeline", "list"], 
        artifacts_dir
    )
    
    # Check that the command succeeded
    assert exit_code == 0, f"Command failed with stderr: {stderr}"
    
    # Check that output contains expected pipeline info
    assert "Available Pipelines" in stdout
    
    # Just check for two known pipelines that should be present
    assert re.search(r"commit_message_generation", stdout, re.IGNORECASE) is not None
    assert re.search(r"youtube_", stdout, re.IGNORECASE) is not None


def test_pipeline_show(temp_dir):
    """Test the pipeline show command."""
    # Create artifacts directory
    artifacts_dir = temp_dir / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    
    # Create a task_history.json file
    with open(artifacts_dir / "task_history.json", "w") as f:
        f.write('{"tasks": {}}')
    
    # Run the command to show a specific pipeline
    exit_code, stdout, stderr = run_praxis_command(
        ["pipeline", "show", "youtube_transcribe"],
        artifacts_dir
    )
    
    # Check that the command succeeded
    assert exit_code == 0, f"Command failed with stderr: {stderr}"
    
    # Check that output contains expected pipeline info
    assert "youtube_transcribe" in stdout
    assert "Steps" in stdout


def test_pipeline_show_json_format(artifacts_dir):
    """Test the pipeline show command with JSON output format."""
    # Run the command to show a specific pipeline in JSON format
    exit_code, stdout, stderr = run_praxis_command(
        ["pipeline", "show", "youtube_transcribe", "--format", "json"],
        artifacts_dir
    )
    
    # Check that the command succeeded
    assert exit_code == 0, f"Command failed with stderr: {stderr}"
    
    # Try to parse JSON output
    try:
        pipeline_info = json.loads(stdout)
        assert pipeline_info["id"] == "youtube_transcribe"
        assert "steps" in pipeline_info
    except json.JSONDecodeError:
        pytest.fail("Output is not valid JSON")


# Parametrize with (pipeline_name, required_params, expected_artifacts)
@pytest.mark.parametrize(
    "pipeline_name,params,expected_artifacts",
    [
        (
            "text_analysis",
            {"transcript": "This is a test transcript for analysis."},
            ["categories", "overview", "chapters", "qa_pairs"]
        ),
        # Add more pipeline tests as needed
    ]
)
def test_pipeline_run(artifacts_dir, pipeline_name, params, expected_artifacts):
    """Test running different pipelines."""
    # Prepare command arguments
    args = ["pipeline", "run", pipeline_name, "--no-interactive"]
    for key, value in params.items():
        args.extend(["--param", f"{key}={value}"])
    
    # Run the command
    exit_code, stdout, stderr = run_praxis_command(args, artifacts_dir)
    
    # Check that the command succeeded
    assert exit_code == 0, f"Command failed with stderr: {stderr}"
    
    # Extract task ID from output
    task_id_match = re.search(r"Task ID: ([a-f0-9-]+)", stdout)
    assert task_id_match, "Could not find task ID in output"
    
    task_id = task_id_match.group(1)
    
    # Check that task was successful
    assert is_task_successful(task_id, artifacts_dir), f"Task {task_id} did not complete successfully"
    
    # Check for expected artifacts
    for artifact_name in expected_artifacts:
        assert check_artifact_exists(task_id, artifact_name, artifacts_dir), f"Artifact {artifact_name} not found"


def test_pipeline_export(artifacts_dir, temp_dir):
    """Test exporting a task."""
    # First run a simple pipeline to get a task
    params = {"transcript": "This is a test transcript for analysis."}
    args = ["pipeline", "run", "text_analysis", "--no-interactive"]
    for key, value in params.items():
        args.extend(["--param", f"{key}={value}"])
    
    # Run the command
    exit_code, stdout, stderr = run_praxis_command(args, artifacts_dir)
    assert exit_code == 0, f"Command failed with stderr: {stderr}"
    
    # Extract task ID from output
    task_id_match = re.search(r"Task ID: ([a-f0-9-]+)", stdout)
    assert task_id_match, "Could not find task ID in output"
    task_id = task_id_match.group(1)
    
    # Now export the task
    export_path = temp_dir / "export"
    export_args = ["pipeline", "export", task_id, "--dest", str(export_path)]
    exit_code, stdout, stderr = run_praxis_command(export_args, artifacts_dir)
    
    # Check that the export succeeded
    assert exit_code == 0, f"Export command failed with stderr: {stderr}"
    
    # Check that export directory exists
    assert export_path.exists(), "Export directory was not created"
    
    # Check that expected files were exported
    assert (export_path / "task_info.json").exists(), "task_info.json not found in export" 