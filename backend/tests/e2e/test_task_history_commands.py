"""
Tests for task_history commands
"""
import pytest
import re
import json
import os
import subprocess
import uuid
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


def test_task_history_list_empty(temp_dir):
    """Test the task_history list command with an empty history."""
    # Create artifacts directory
    artifacts_dir = temp_dir / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    
    # Create a task_history.json file with empty tasks
    with open(artifacts_dir / "task_history.json", "w") as f:
        f.write('{"tasks": {}}')
    
    # Run the command
    exit_code, stdout, stderr = run_praxis_command(
        ["task_history", "list"],
        artifacts_dir
    )
    
    # Check that the command succeeded
    assert exit_code == 0, f"Command failed with stderr: {stderr}"
    
    # Check that output indicates empty history
    assert "Task history is empty" in stdout


def test_task_history_list_with_tasks(temp_dir):
    """Test the task_history list command with some tasks."""
    # Create artifacts directory
    artifacts_dir = temp_dir / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    
    # Create a task_history.json file with some tasks
    task_id = str(uuid.uuid4())
    task_id_short = task_id[:8]
    
    task_history = {
        "tasks": {
            task_id: {
                "task_id": task_id,
                "id": task_id_short,
                "pipeline_id": "test_pipeline",
                "status": "completed",
                "created_at": "2025-03-25T10:00:00+00:00"
            }
        }
    }
    
    with open(artifacts_dir / "task_history.json", "w") as f:
        json.dump(task_history, f)
    
    # Run the command
    exit_code, stdout, stderr = run_praxis_command(
        ["task_history", "list"],
        artifacts_dir
    )
    
    # Check that the command succeeded
    assert exit_code == 0, f"Command failed with stderr: {stderr}"
    
    # Check that output contains task info
    assert "Task History" in stdout
    assert task_id_short in stdout
    assert "test_pipeline" in stdout
    assert "completed" in stdout


def test_task_history_show(temp_dir):
    """Test the task_history show command."""
    # Create artifacts directory
    artifacts_dir = temp_dir / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    
    # Create a task_history.json file with a task
    task_id = str(uuid.uuid4())
    task_id_short = task_id[:8]
    
    task_history = {
        "tasks": {
            task_id: {
                "task_id": task_id,
                "id": task_id_short,
                "pipeline_id": "test_pipeline",
                "status": "completed",
                "created_at": "2025-03-25T10:00:00+00:00",
                "params": {"test_param": "test_value"},
                "artifacts": {
                    "test_artifact": {
                        "path": "test.json",
                        "type": "json",
                        "size": 100
                    }
                }
            }
        }
    }
    
    with open(artifacts_dir / "task_history.json", "w") as f:
        json.dump(task_history, f)
    
    # Create task artifact directory and file
    task_dir = artifacts_dir / task_id
    task_dir.mkdir(exist_ok=True)
    
    with open(task_dir / "test.json", "w") as f:
        f.write('{"test": "data"}')
    
    # Run the command
    exit_code, stdout, stderr = run_praxis_command(
        ["task_history", "show", task_id_short],
        artifacts_dir
    )
    
    # Check that the command succeeded
    assert exit_code == 0, f"Command failed with stderr: {stderr}"
    
    # Check that output contains expected info
    assert "Task Details" in stdout
    assert task_id in stdout
    assert "test_pipeline" in stdout
    assert "completed" in stdout
    assert "test_artifact" in stdout 