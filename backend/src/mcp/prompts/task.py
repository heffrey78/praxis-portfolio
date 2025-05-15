"""Task-related prompts for the MCP server."""

from typing import Any, Dict, List, Optional
import json

from mcp.server.fastmcp import FastMCP, Context
from mcp.server.fastmcp.prompts import base

from src.core.dependency_container import DependencyContainer


def register_task_prompts(server: FastMCP) -> None:
    """Register all task-related prompts with the MCP server.
    
    Args:
        server: The MCP server instance
    """
    @server.prompt()
    async def task_analysis(ctx: Context, task_id: str) -> List[base.Message]:
        """Generate a prompt to analyze task results and artifacts.
        
        Args:
            task_id: ID of the task to analyze
            
        Returns:
            List[base.Message]: List of prompt messages
            
        Raises:
            ValueError: If the task is not found
        """
        # Get the Praxis context from the server context
        praxis_ctx = ctx.request_context.lifespan_context
        container = praxis_ctx.container
        
        # Get the task manager and artifact manager
        task_manager = container.get_task_manager()
        artifact_manager = container.get_artifact_manager()
        
        # Get task details
        details = task_manager.get_task_details(task_id)
        if not details:
            raise ValueError(f"Task '{task_id}' not found")
        
        # Get pipeline details
        pipeline_registry = container.get_pipeline_registry()
        pipeline = pipeline_registry.get(details["pipeline_id"])
        
        # Build task overview
        task_overview = [
            f"Task ID: {task_id}",
            f"Pipeline: {details['pipeline_id']}",
            f"Status: {details['status']}",
            f"Created: {details['created_at']}",
            f"Parameters: {json.dumps(details['params'], indent=2)}"
        ]
        
        if details.get("error"):
            task_overview.append(f"Error: {details['error']}")
        
        # Build step analysis
        step_analysis = []
        for step in details.get("steps", []):
            step_info = [
                f"### Step: {step['name']}",
                f"Plugin: {step.get('plugin', 'Unknown')}",
                f"Status: {step['status']}"
            ]
            
            if step.get("start_time"):
                step_info.append(f"Started: {step['start_time']}")
            
            if step.get("end_time"):
                step_info.append(f"Ended: {step['end_time']}")
                
            if step.get("error"):
                step_info.append(f"Error: {step['error']}")
            
            # List artifacts
            if step.get("artifacts"):
                step_info.append("Artifacts:")
                for name, info in step["artifacts"].items():
                    step_info.append(f"- {name}: {info['type']}, {info['size']} bytes")
            
            step_analysis.append("\n".join(step_info))
        
        # Get available artifacts
        task_dir = artifact_manager.get_task_dir(task_id)
        artifact_analysis = []
        
        if task_dir.exists():
            # List folders
            for folder in ["json", "text"]:
                folder_path = task_dir / folder
                if folder_path.exists():
                    artifact_files = list(folder_path.glob("*.*"))
                    if artifact_files:
                        artifact_analysis.append(f"\n### {folder.upper()} Files:")
                        for file in artifact_files:
                            size = file.stat().st_size
                            artifact_analysis.append(f"- {file.name} ({size} bytes)")
            
            # List root files
            root_files = [f for f in task_dir.glob("*.*") if f.is_file()]
            if root_files:
                artifact_analysis.append("\n### Root Files:")
                for file in root_files:
                    size = file.stat().st_size
                    artifact_analysis.append(f"- {file.name} ({size} bytes)")
        
        # Build final messages
        system_message = base.UserMessage(
            f"You are analyzing the results of a Praxis pipeline execution. "
            f"Task ID: {task_id}, Pipeline: {details['pipeline_id']}, Status: {details['status']}"
        )
        
        user_message = base.UserMessage(
            f"# Task Analysis: {task_id}\n"
            f"\n"
            f"## Task Overview\n"
            f"\n"
            f"{chr(10).join(task_overview)}\n"
            f"\n"
            f"## Step Details\n"
            f"\n"
            f"{chr(10).join(step_analysis)}\n"
            f"\n"
            f"## Available Artifacts\n"
            f"\n"
            f"{''.join(artifact_analysis)}\n"
            f"\n"
            f"Please analyze the results of this pipeline execution. "
            f"What insights can you provide about the task's success, any errors encountered, "
            f"and the artifacts produced?"
        )
        
        assistant_message = base.AssistantMessage(
            "I'll analyze the results of this pipeline execution."
        )
        
        return [system_message, user_message, assistant_message] 