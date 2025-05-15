"""Task-related tools for the MCP server."""

import os
import shutil
from typing import Any, Dict, List, Optional
from pathlib import Path

from mcp.server.fastmcp import FastMCP, Context

from src.core.dependency_container import DependencyContainer


def register_task_tools(server: FastMCP) -> None:
    """Register all task-related tools with the MCP server.
    
    Args:
        server: The MCP server instance
    """
    @server.tool()
    async def export_task_artifacts(ctx: Context, task_id: str, export_path: Optional[str] = None) -> Dict[str, Any]:
        """Export artifacts from a task to a directory.
        
        Args:
            task_id: ID of the task
            export_path: Optional path to export artifacts to. If not provided, a temporary directory will be used.
            
        Returns:
            Dict[str, Any]: Export information
            
        Raises:
            ValueError: If the task is not found
        """
        # Get the Praxis context from the server context
        praxis_ctx = ctx.request_context.lifespan_context
        container = praxis_ctx['container']
        
        # Get the artifact manager
        artifact_manager = container.get_artifact_manager()
        
        # Get task directory
        task_dir = artifact_manager.get_task_dir(task_id)
        if not task_dir.exists():
            raise ValueError(f"Task '{task_id}' not found or has no artifacts")
        
        # Create export directory if not provided
        if not export_path:
            export_path = os.path.join(os.getcwd(), f"export_{task_id}")
        
        # Ensure export directory exists
        export_dir = Path(export_path)
        export_dir.mkdir(parents=True, exist_ok=True)
        
        # Copy all artifacts to the export directory
        artifact_count = 0
        for subdir in ["", "json", "text"]:
            src_dir = task_dir / subdir if subdir else task_dir
            dst_dir = export_dir / subdir if subdir else export_dir
            
            if src_dir.exists():
                dst_dir.mkdir(parents=True, exist_ok=True)
                
                # Copy all files
                for file in src_dir.glob("*.*"):
                    if file.is_file():
                        shutil.copy2(file, dst_dir / file.name)
                        artifact_count += 1
        
        return {
            "task_id": task_id,
            "export_path": str(export_dir),
            "artifact_count": artifact_count
        }
    
    @server.tool()
    async def clear_task_history(ctx: Context) -> Dict[str, Any]:
        """Clear the task history.
        
        Returns:
            Dict[str, Any]: Clear operation status
        """
        # Get the Praxis context from the server context
        praxis_ctx = ctx.request_context.lifespan_context
        container = praxis_ctx['container']
        
        # Get the task manager
        task_manager = container.get_task_manager()
        
        # Clear history
        cleared_count = task_manager.clear_history()
        
        return {
            "success": True,
            "cleared_count": cleared_count
        }
    
    @server.tool()
    async def get_tasks(ctx: Context) -> List[Dict[str, Any]]:
        """Get all task history.
        
        Returns:
            List[Dict[str, Any]]: List of task history entries
        """
        # Get the Praxis context from the server context
        praxis_ctx = ctx.request_context.lifespan_context
        container = praxis_ctx['container']
        
        # Get the task manager
        task_manager = container.get_task_manager()
        
        # Get all tasks
        tasks = []
        for task_id in task_manager.get_all_task_ids():
            task_details = task_manager.get_task_details(task_id)
            if task_details:
                tasks.append(task_details)
                
        # Sort by creation time (newest first)
        tasks.sort(key=lambda x: x.get("created_at", 0), reverse=True)
                
        return tasks 