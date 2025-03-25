"""
Tests for plugin commands
"""
import pytest
import os
import subprocess
import json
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


def test_plugin_list():
    """Test the plugin list command."""
    # Run the command
    exit_code, stdout, stderr = run_praxis_command(["plugin", "list"])
    
    # Check that the command succeeded
    assert exit_code == 0, f"Command failed with stderr: {stderr}"
    
    # Check that output contains expected sections
    assert "Available Plugins" in stdout
    
    # Check for some expected plugin categories
    for category in ["Source", "Transform"]:
        assert category in stdout


def test_plugin_info():
    """Test the plugin info command."""
    # Run the command for a specific plugin
    exit_code, stdout, stderr = run_praxis_command(["plugin", "info", "audio_extract"])
    
    # Check that the command succeeded
    assert exit_code == 0, f"Command failed with stderr: {stderr}"
    
    # Try to parse JSON output
    try:
        plugin_info = json.loads(stdout)
        # Check that it contains expected fields
        assert "requirements" in plugin_info
        assert "outputs" in plugin_info
    except json.JSONDecodeError:
        pytest.fail("Output is not valid JSON") 