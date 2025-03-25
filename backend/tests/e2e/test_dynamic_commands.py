"""
Tests for dynamic pipeline generation commands
"""
import pytest
import os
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


def test_dynamic_show_capabilities():
    """Test the dynamic show-capabilities command."""
    # Run the command
    exit_code, stdout, stderr = run_praxis_command(["dynamic", "show-capabilities"])
    
    # Check that the command succeeded
    assert exit_code == 0, f"Command failed with stderr: {stderr}"
    
    # Check that output contains expected info
    assert "Plugin Capabilities" in stdout
    assert "Input Types" in stdout
    assert "Output Types" in stdout


def test_dynamic_generate(temp_dir):
    """Test the dynamic generate command in dry-run mode."""
    # Create a temporary file to save the pipeline
    pipeline_file = temp_dir / "test_dynamic_pipeline.yaml"
    
    # Run the command with dry-run flag
    exit_code, stdout, stderr = run_praxis_command([
        "dynamic", "generate",
        "--input", "video_url",
        "--outputs", "transcript",
        "--name", "test_dynamic",
        "--save", str(pipeline_file),
        "--dry-run"
    ])
    
    # Check that the command succeeded
    assert exit_code == 0, f"Command failed with stderr: {stderr}"
    
    # Check that output contains expected info
    assert "Pipeline Definition" in stdout
    assert "test_dynamic" in stdout
    
    # Check that the pipeline file was created
    assert pipeline_file.exists(), "Pipeline file was not created"
    
    # Check that the pipeline file contains expected content
    with open(pipeline_file, "r") as f:
        pipeline_content = f.read()
    
    assert "id: test_dynamic" in pipeline_content
    assert "steps:" in pipeline_content 