"""Task-related resources for the MCP server."""

import json
from typing import Any, Dict, List, Optional
from pathlib import Path

from mcp.server.fastmcp import FastMCP, Context

from src.core.dependency_container import DependencyContainer


def register_task_resources(server: FastMCP) -> None:
    """Register all task-related resources with the MCP server.
    
    Args:
        server: The MCP server instance
    """
    @server.resource("tasks://recent")
    def list_recent_tasks() -> str:
        """List recent task executions.
        
        Returns:
            str: JSON string containing task information
        """
        ctx: Context = server.get_context()
        # Get the Praxis context from the server context
        praxis_ctx = ctx.request_context.lifespan_context
        container = praxis_ctx['container']
        
        # Get the task manager
        task_manager = container.get_task_manager()
        
        # Get task history
        tasks = task_manager.get_task_history()
        
        # We don't need to modify the task history data, just return it as JSON
        return json.dumps(tasks)
    
    @server.resource("task://{task_id}")
    def get_task_details(task_id: str) -> str:
        """Get detailed information about a specific task.
        
        Args:
            task_id: ID of the task to retrieve
            
        Returns:
            str: JSON string containing task details
            
        Raises:
            ValueError: If the task is not found
        """
        ctx: Context = server.get_context()
        # Get the Praxis context from the server context
        praxis_ctx = ctx.request_context.lifespan_context
        container = praxis_ctx['container']
        
        # Get the task manager
        task_manager = container.get_task_manager()
        
        # Get task details
        details = task_manager.get_task_details(task_id)
        if not details:
            raise ValueError(f"Task '{task_id}' not found")
        
        # Add list of available artifacts
        artifact_manager = container.get_artifact_manager()
        task_dir = artifact_manager.get_task_dir(task_id)
        if task_dir.exists():
            details["artifacts"] = _list_artifacts(task_dir)
        
        return json.dumps(details)
    
    @server.resource("artifact://{task_id}/{artifact_name}")
    def get_task_artifact(task_id: str, artifact_name: str) -> str:
        """Get a specific artifact from a task.
        
        Args:
            task_id: ID of the task
            artifact_name: Name of the artifact
            
        Returns:
            str: Content of the artifact
            
        Raises:
            ValueError: If the task or artifact is not found
        """
        ctx: Context = server.get_context()
        # Get the Praxis context from the server context
        praxis_ctx = ctx.request_context.lifespan_context
        container = praxis_ctx['container']
        
        # Get the artifact manager
        artifact_manager = container.get_artifact_manager()
        
        # Check if task directory exists
        task_dir = artifact_manager.get_task_dir(task_id)
        if not task_dir.exists():
            raise ValueError(f"Task '{task_id}' not found")
        
        # Look for the artifact in common locations
        artifact_paths = [
            task_dir / f"{artifact_name}.txt",
            task_dir / f"{artifact_name}.json",
            task_dir / "json" / f"{artifact_name}.json",
            task_dir / "text" / f"{artifact_name}.txt"
        ]
        
        for path in artifact_paths:
            if path.exists():
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        return f.read()
                except Exception as e:
                    raise ValueError(f"Error reading artifact '{artifact_name}': {str(e)}")
        
        raise ValueError(f"Artifact '{artifact_name}' not found for task '{task_id}'")


def _list_artifacts(task_dir: Path) -> Dict[str, Dict[str, Any]]:
    """List artifacts in a task directory.
    
    Args:
        task_dir: Path to the task directory
        
    Returns:
        Dict[str, Dict[str, Any]]: Map of artifact names to info objects
    """
    artifacts = {}
    
    # Check JSON directory
    json_dir = task_dir / "json"
    if json_dir.exists():
        for file in json_dir.glob("*.json"):
            name = file.stem
            artifacts[name] = {
                "path": str(file.relative_to(task_dir)),
                "type": "json",
                "size": file.stat().st_size
            }
    
    # Check text directory
    text_dir = task_dir / "text"
    if text_dir.exists():
        for file in text_dir.glob("*.txt"):
            name = file.stem
            artifacts[name] = {
                "path": str(file.relative_to(task_dir)),
                "type": "text",
                "size": file.stat().st_size
            }
    
    # Check root directory
    for file in task_dir.glob("*.json"):
        name = file.stem
        artifacts[name] = {
            "path": str(file.relative_to(task_dir)),
            "type": "json",
            "size": file.stat().st_size
        }
    
    for file in task_dir.glob("*.txt"):
        name = file.stem
        artifacts[name] = {
            "path": str(file.relative_to(task_dir)),
            "type": "text",
            "size": file.stat().st_size
        }
    
    return artifacts 