import os
import json
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple


def run_command(
    command: List[str], 
    cwd: Optional[str] = None,
    env: Optional[Dict[str, str]] = None
) -> Tuple[int, str, str]:
    """
    Run a shell command and return its exit code, stdout, and stderr.
    
    Args:
        command: List of command and arguments
        cwd: Working directory to run the command in
        env: Environment variables to set
    
    Returns:
        Tuple of (exit_code, stdout, stderr)
    """
    # Merge environment with current environment
    full_env = os.environ.copy()
    if env:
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


def run_praxis_command(
    args: List[str], 
    artifacts_dir: Optional[Path] = None,
    cwd: Optional[str] = None
) -> Tuple[int, str, str]:
    """
    Run a praxis command and return its exit code, stdout, and stderr.
    
    Args:
        args: List of arguments to pass to praxis
        artifacts_dir: Path to artifacts directory
        cwd: Working directory to run the command in
    
    Returns:
        Tuple of (exit_code, stdout, stderr)
    """
    command = ["pdm", "run", "praxis"]
    command.extend(args)
    
    env = {}
    if artifacts_dir:
        env["PRAXIS_ARTIFACTS_DIR"] = str(artifacts_dir)
    
    return run_command(command, cwd, env)


def is_task_successful(task_id: str, artifacts_dir: Path) -> bool:
    """
    Check if a task was successful by examining task_history.json.
    
    Args:
        task_id: The ID of the task to check
        artifacts_dir: Path to the artifacts directory
    
    Returns:
        True if the task has a status of "completed", False otherwise
    """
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


def check_artifact_exists(task_id: str, artifact_name: str, artifacts_dir: Path) -> bool:
    """
    Check if an artifact exists for a task.
    
    Args:
        task_id: The ID of the task
        artifact_name: The name of the artifact
        artifacts_dir: Path to the artifacts directory
    
    Returns:
        True if the artifact exists, False otherwise
    """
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


def get_artifact_content(task_id: str, artifact_name: str, artifacts_dir: Path) -> Optional[Any]:
    """
    Get the content of an artifact.
    
    Args:
        task_id: The ID of the task
        artifact_name: The name of the artifact
        artifacts_dir: Path to the artifacts directory
    
    Returns:
        The content of the artifact, or None if not found or not a valid format
    """
    # Check history for artifact path
    history_file = artifacts_dir / "task_history.json"
    if not history_file.exists():
        return None
    
    with open(history_file, "r") as f:
        history = json.load(f)
    
    tasks = history.get("tasks", {})
    task = tasks.get(task_id, {})
    artifacts = task.get("artifacts", {})
    artifact = artifacts.get(artifact_name, {})
    rel_path = artifact.get("path", "")
    artifact_type = artifact.get("type", "")
    
    if not rel_path:
        return None
    
    # Get artifact file
    artifact_path = artifacts_dir / task_id / rel_path
    if not artifact_path.exists():
        return None
    
    # Read content
    with open(artifact_path, "r") as f:
        if artifact_type == "json":
            try:
                return json.load(f)
            except json.JSONDecodeError:
                return None
        else:
            return f.read() 