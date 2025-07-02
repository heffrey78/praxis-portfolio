"""
Simple test for task_history list command to verify our test approach works.
"""

import os
import subprocess
from typing import Any


def run_command(
    command: list[str], cwd: str | None = None, env: dict[str, str] | None = None
) -> tuple[int, str, str]:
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


def test_task_history_list_command(temp_dir: Any) -> None:
    """Test the task_history list command."""
    # Create a temporary artifacts directory
    artifacts_dir = temp_dir / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)

    # Create a task_history.json file with empty tasks
    with (artifacts_dir / "task_history.json").open("w") as f:
        f.write('{"tasks": {}}')

    # Set up environment to use our temporary artifacts directory
    env = {"PRAXIS_ARTIFACTS_DIR": str(artifacts_dir)}

    # Run the command
    exit_code, stdout, stderr = run_command(
        ["pdm", "run", "praxis", "task_history", "list"], env=env
    )

    # Check that the command succeeded
    assert exit_code == 0, f"Command failed with stderr: {stderr}"

    # Just check for "Task History" heading - don't assert specific content
    assert "Task History" in stdout

    print("Task history output:")
    print(stdout)
