from typing import Dict, Any, Optional, List, TYPE_CHECKING
import uuid
import json
import shutil
from datetime import datetime, UTC
from pathlib import Path
import os
import logging
from .artifact_manager import ArtifactManager
from .artifacts.commands import ArtifactCommand, CommandStatus
from .artifacts.middleware import create_middleware_handler, MiddlewareHandler

if TYPE_CHECKING:
    from src.core.dependency_container import DependencyContainer

logger = logging.getLogger(__name__)

class TaskManager:
    def __init__(self, base_dir: str, container: Optional['DependencyContainer'] = None):
        self.base_dir = Path(base_dir)
        self.history_file = self.base_dir / "task_history.json"
        self._container = container
        self.artifact_manager = ArtifactManager(base_dir)
        
        # Register artifact history middleware
        self._register_artifact_middleware()
        
        self._ensure_base_dir()
    
    def _ensure_base_dir(self) -> None:
        """Ensure the base directory exists."""
        self.base_dir.mkdir(parents=True, exist_ok=True)
    
    def _register_artifact_middleware(self) -> None:
        """Register middleware handler for updating task history with artifacts."""
        self.artifact_manager.command_handler.middleware.use(
            self._create_artifact_history_handler()
        )
        
    def _create_artifact_history_handler(self) -> MiddlewareHandler:
        """Create middleware handler for updating task history with artifacts."""
        @create_middleware_handler("update_task_history")
        async def update_task_history(command: ArtifactCommand) -> Optional[ArtifactCommand]:
            if command.status == CommandStatus.COMPLETED:
                try:
                    # Read current task history
                    tasks = self._read_task_history()
                    if not tasks or command.task_id not in tasks:
                        logger.warning(f"Task {command.task_id} not found in history")
                        return command
                        
                    # Update artifacts in task history
                    task_record = tasks[command.task_id]
                    if "artifacts" not in task_record:
                        task_record["artifacts"] = {}
                        
                    # Create artifact record
                    if command.subdir:
                        artifact_path = str(Path(command.subdir) / command.filename)
                    else:
                        artifact_path = command.filename
                    
                    # Get current step from step_progress
                    current_step = None
                    step_progress = task_record.get("step_progress", {})
                    for step_name, step_info in step_progress.items():
                        if step_info.get("status") == "running":
                            current_step = step_name
                            break
                    
                    task_record["artifacts"][command.filename] = {
                        "path": artifact_path,
                        "type": command.content_type,
                        "size": command.metadata.get("size"),
                        "created_at": command.timestamp.isoformat(),
                        "command_id": str(command.id),
                        "step": current_step  # Associate artifact with current step
                    }
                    
                    # Update task history
                    self._append_history_record(task_record)
                    logger.debug(f"Updated task history with artifact: {command.filename}")
                    
                except Exception as e:
                    logger.error(f"Failed to update task history for artifact {command.filename}: {e}")
                    
            return command
            
        return update_task_history
    
    def create_task(self, pipeline_id: str, params: Dict[str, Any]) -> str:
        """Create a new task with a unique ID.
        
        Args:
            pipeline_id: The ID of the pipeline being run
            params: The parameters passed to the pipeline
            
        Returns:
            The unique task ID (UUID)
        """
        task_id = str(uuid.uuid4())
        task_dir = self.base_dir / task_id
        task_dir.mkdir(parents=True, exist_ok=True)
        
        record = {
            "task_id": task_id,
            "pipeline_id": pipeline_id,
            "params": params,
            "created_at": datetime.now(UTC).isoformat(),
            "status": "created",
            "artifacts": {},  # Initialize empty artifacts dict
            "step_progress": {}  # Initialize empty step progress
        }
        
        self._append_history_record(record)
        return task_id
    
    def _append_history_record(self, record: Dict[str, Any]) -> None:
        """Append a task record to the history file."""
        history_data = {"tasks": {}}
        if self.history_file.exists():
            with open(self.history_file, "r", encoding="utf-8") as f:
                history_data = json.load(f)
        
        task_id = record["task_id"]
        history_data["tasks"][task_id] = record
        
        with open(self.history_file, "w", encoding="utf-8") as f:
            json.dump(history_data, f, indent=2)
    
    def get_task_dir(self, task_id: str) -> Path:
        """Get the directory for a specific task."""
        return self.base_dir / task_id
    
    def find_task_by_params(self, pipeline_id: str, param_key: str, param_value: str) -> Optional[str]:
        """Find a task by pipeline ID and a specific parameter value."""
        if not self.history_file.exists():
            return None
            
        with open(self.history_file, "r", encoding="utf-8") as f:
            history_data = json.load(f)
            
        for task_id, task in history_data["tasks"].items():
            if (task["pipeline_id"] == pipeline_id and 
                param_key in task["params"] and 
                str(task["params"][param_key]) == param_value):
                return task_id
        
        return None 

    def _format_task_record(self, task_id: str, task: Dict[str, Any]) -> Dict[str, Any]:
        """Format a task record for display/API use."""
        created_at = self._parse_iso_date(task["created_at"])
        
        # Get step information
        steps = []
        task_dir = self.get_task_dir(task_id)
        
        # Get step progress from task record
        step_progress = task.get("step_progress", {})
        
        # Get pipeline definition to get step info
        pipeline_def = None
        if self._container is not None:
            pipeline_registry = self._container.get_pipeline_registry()
            pipeline_def = pipeline_registry.get(task["pipeline_id"])
        
        if pipeline_def:
            for step in pipeline_def.steps:
                step_info = {
                    "name": step.name,
                    "plugin": step.plugin,
                    "status": step_progress.get(step.name, {}).get("status", "pending"),
                    "start_time": step_progress.get(step.name, {}).get("start_time"),
                    "end_time": step_progress.get(step.name, {}).get("end_time"),
                    "error": step_progress.get(step.name, {}).get("error"),
                    "artifacts": {}
                }
                
                # Include progress information if available
                if "progress" in step_progress.get(step.name, {}):
                    step_info["progress"] = step_progress[step.name]["progress"]
                if "message" in step_progress.get(step.name, {}):
                    step_info["message"] = step_progress[step.name]["message"]
                
                # Include artifacts from task history
                for artifact_name, artifact_info in task.get("artifacts", {}).items():
                    # Only include artifacts that belong to this step
                    if artifact_info.get("step") == step.name:
                        step_info["artifacts"][artifact_name] = artifact_info
                
                steps.append(step_info)
        
        return {
            "id": task_id[:8],
            "task_id": task_id,
            "pipeline_id": task["pipeline_id"],
            "created_at": created_at.strftime("%b %d, %Y %H:%M"),
            "params": task.get("params", {}),
            "status": task.get("status", "unknown"),
            "error": task.get("error"),
            "steps": steps,
            "artifacts": task.get("artifacts", {}),  # Include all artifacts at task level
            "step_progress": task.get("step_progress", {}) # Include the raw step progress data
        }
        
    def _read_task_history(self) -> Optional[Dict[str, Dict[str, Any]]]:
        """Read and parse the task history file."""
        if not self.history_file.exists():
            return None
            
        try:
            with open(self.history_file, "r", encoding="utf-8") as f:
                history = json.load(f)
            return history.get("tasks", {})
        except json.JSONDecodeError:
            raise ValueError("Task history file is corrupted")
        except Exception as e:
            raise ValueError(f"Failed to read task history: {str(e)}")
            
    def _parse_iso_date(self, date_str: str) -> datetime:
        """Parse an ISO format date string to datetime."""
        return datetime.fromisoformat(date_str.replace("Z", "+00:00"))

    def get_task_history(self) -> List[Dict[str, Any]]:
        """Get all tasks from history, sorted by creation date (newest first).
        
        Returns:
            List of task records with formatted fields for display
        """
        tasks = self._read_task_history()
        if not tasks:
            return []
            
        # Convert tasks dict to list and format records
        task_list = [
            self._format_task_record(task_id, task)
            for task_id, task in tasks.items()
        ]
        
        # Sort by creation date (newest first)
        return sorted(task_list, key=lambda x: x["created_at"], reverse=True)
            
    def export_task(self, task_id: str, destination: Path, compress: bool = False) -> Path:
        """Export a task's artifact directory to a destination.
        
        Args:
            task_id: The ID of the task to export
            destination: Path to export to
            compress: Whether to create a zip archive
            
        Returns:
            Path to the exported directory or zip file
            
        Raises:
            ValueError: If task doesn't exist or destination is invalid
        """
        task_dir = self.get_task_dir(task_id)
        if not task_dir.exists():
            raise ValueError(f"Task directory not found: {task_id}")
            
        # Ensure destination parent exists
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
            
        if compress:
            # For zip archives, ensure we create the zip in the destination directory
            if destination.is_dir() or not destination.suffix:
                # If destination is a directory or has no extension, create zip inside it
                zip_path = destination / f"{task_id}.zip"
                base_name = str(destination / task_id)
            else:
                # If destination specifies a file name, use that
                zip_path = destination.with_suffix('.zip')
                base_name = str(destination.with_suffix(''))
                
            # Create zip archive
            shutil.make_archive(
                base_name,  # Base name for the archive
                'zip',
                task_dir
            )
            return zip_path
        else:
            # For directory copy, ensure we create a subdirectory with the task ID
            if destination.is_dir() or not destination.suffix:
                # If destination is a directory, create task_id subdirectory
                target_dir = destination / task_id
            else:
                # If destination specifies a name, use that
                target_dir = destination
                
            if target_dir.exists():
                raise ValueError(f"Destination already exists: {target_dir}")
                
            # Copy directory
            shutil.copytree(task_dir, target_dir)
            return target_dir
            
    def get_task_details(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get formatted details for a specific task.
        
        Args:
            task_id: The ID of the task (can be full UUID or short 8-char version)
            
        Returns:
            Formatted task details or None if task not found
            
        Raises:
            ValueError: If task history file is corrupted or multiple tasks match
        """
        try:
            tasks = self._read_task_history()
            if not tasks:
                return None
                
            # First try exact match
            if task_id in tasks:
                task = tasks[task_id]
            else:
                # Try to match against short ID (first 8 chars)
                matching_tasks = [
                    (tid, t) for tid, t in tasks.items()
                    if tid.startswith(task_id) or tid[:8] == task_id
                ]
                
                if not matching_tasks:
                    return None
                    
                if len(matching_tasks) > 1:
                    raise ValueError(f"Multiple tasks match ID '{task_id}'. Please use a more specific ID.")
                    
                task_id, task = matching_tasks[0]
            
            return self._format_task_record(task_id, task)
            
        except ValueError:
            raise 

    def update_task_status(self, task_id: str, status: str) -> None:
        """Update the status of a task.
        
        Args:
            task_id: The ID of the task to update
            status: The new status value
        """
        tasks = self._read_task_history()
        if not tasks or task_id not in tasks:
            raise ValueError(f"Task not found: {task_id}")
            
        tasks[task_id]["status"] = status
        
        with open(self.history_file, "w", encoding="utf-8") as f:
            json.dump({"tasks": tasks}, f, indent=2)
    
    def set_task_error(self, task_id: str, error: str) -> None:
        """Set an error message for a task.
        
        Args:
            task_id: The ID of the task to update
            error: The error message
        """
        tasks = self._read_task_history()
        if not tasks or task_id not in tasks:
            raise ValueError(f"Task not found: {task_id}")
            
        tasks[task_id]["error"] = error
        tasks[task_id]["status"] = "failed"
        
        with open(self.history_file, "w", encoding="utf-8") as f:
            json.dump({"tasks": tasks}, f, indent=2)

    def update_step_progress(self, task_id: str, step_name: str, status: str, error: Optional[str] = None, 
                           start_time: Optional[float] = None, end_time: Optional[float] = None,
                           progress: Optional[float] = None, message: Optional[str] = None,
                           plugin: Optional[str] = None) -> None:
        """Update the progress of a specific step.
        
        Args:
            task_id: The ID of the task
            step_name: The name of the step
            status: The new status value
            error: Optional error message
            start_time: Optional start time (Unix timestamp)
            end_time: Optional end time (Unix timestamp)
            progress: Optional progress percentage (0-100)
            message: Optional status message
            plugin: Optional plugin name used for this step
        """
        tasks = self._read_task_history()
        if not tasks or task_id not in tasks:
            raise ValueError(f"Task not found: {task_id}")
            
        # Initialize step_progress if not present
        if "step_progress" not in tasks[task_id]:
            tasks[task_id]["step_progress"] = {}
            
        # Get task directory
        task_dir = self.get_task_dir(task_id)
        
        # Collect artifacts for this step
        artifacts = {}
        
        # Helper function to collect artifacts
        def collect_artifacts(directory: Path, file_type: str) -> None:
            if directory.exists():
                for file in directory.glob(f"*.{file_type}"):
                    name = file.stem
                    artifacts[name] = {
                        "path": str(file.relative_to(task_dir)),
                        "type": file_type,
                        "size": file.stat().st_size
                    }
        
        # Check for artifacts in json, text, and root directories
        json_dir = task_dir / "json"
        text_dir = task_dir / "text"
        
        # Collect artifacts
        collect_artifacts(json_dir, "json")
        collect_artifacts(text_dir, "txt")
        for ext in ["json", "txt"]:
            collect_artifacts(task_dir, ext)
            
        # Check if step progress already exists
        step_data = tasks[task_id]["step_progress"].get(step_name, {})
        
        # Preserve existing data if we're just updating progress
        if status == "running" and step_name in tasks[task_id]["step_progress"] and tasks[task_id]["step_progress"][step_name]["status"] == "running":
            # Keep existing start_time if already set and we're updating progress
            if start_time is None and "start_time" in step_data:
                start_time = step_data["start_time"]
            # Keep existing plugin if already set
            if plugin is None and "plugin" in step_data:
                plugin = step_data["plugin"]
        
        # Update step progress with artifacts and new data
        step_data.update({
            "status": status,
            "error": error,
            "artifacts": artifacts
        })
        
        # Add plugin if provided
        if plugin is not None:
            step_data["plugin"] = plugin
        
        # Add timestamps if provided
        if start_time is not None:
            step_data["start_time"] = start_time
        if end_time is not None:
            step_data["end_time"] = end_time
            
        # Add progress information if provided
        if progress is not None:
            step_data["progress"] = progress
        if message is not None:
            step_data["message"] = message
            
        # Update the step data
        tasks[task_id]["step_progress"][step_name] = step_data
        
        # Get pipeline definition to check fail_on_error flags
        pipeline_id = tasks[task_id]["pipeline_id"]
        pipeline_def = None
        if self._container is not None:
            pipeline_registry = self._container.get_pipeline_registry()
            pipeline_def = pipeline_registry.get(pipeline_id)
        
        if pipeline_def:
            # Create a map of step names to their fail_on_error flags
            step_critical = {
                step.name: step.fail_on_error
                for step in pipeline_def.steps
            }
            
            # Get all step statuses
            step_statuses = []
            critical_failures = []
            non_critical_failures = []
            running_steps = []
            completed_steps = []
            
            # Also collect all artifacts across steps
            all_artifacts = {}
            
            for step_name, step_data in tasks[task_id]["step_progress"].items():
                step_status = step_data["status"]
                is_critical = step_critical.get(step_name, True)  # Default to critical if not found
                
                if step_status == "failed":
                    if is_critical:
                        critical_failures.append(step_name)
                    else:
                        non_critical_failures.append(step_name)
                elif step_status == "running":
                    running_steps.append(step_name)
                elif step_status == "completed":
                    completed_steps.append(step_name)
                
                step_statuses.append(step_status)
                
                # Add step's artifacts to all_artifacts
                if "artifacts" in step_data:
                    all_artifacts.update(step_data["artifacts"])
            
            # Update overall task status based on step statuses
            if critical_failures:
                tasks[task_id]["status"] = "failed"
                tasks[task_id]["error"] = f"Critical step(s) failed: {', '.join(critical_failures)}"
            elif all(s == "completed" for s in step_statuses):
                tasks[task_id]["status"] = "completed"
                if non_critical_failures:
                    tasks[task_id]["error"] = f"Non-critical step(s) failed: {', '.join(non_critical_failures)}"
            elif running_steps:
                tasks[task_id]["status"] = "running"
            else:
                tasks[task_id]["status"] = "pending"
            
            # Store all artifacts at task level
            tasks[task_id]["artifacts"] = all_artifacts
        
        with open(self.history_file, "w", encoding="utf-8") as f:
            json.dump({"tasks": tasks}, f, indent=2)

    def clear_history(self) -> int:
        """Clear all tasks from history and remove their artifact directories.
        
        Returns:
            Number of tasks that were cleared
        """
        if not self.history_file.exists():
            return 0
            
        try:
            tasks = self._read_task_history()
            if not tasks:
                return 0
                
            task_count = len(tasks)
            
            # Remove artifact directories for each task
            for task_id in tasks:
                task_dir = self.get_task_dir(task_id)
                if task_dir.exists():
                    try:
                        shutil.rmtree(task_dir)
                        logger.debug(f"Removed artifact directory: {task_dir}")
                    except Exception as e:
                        logger.warning(f"Failed to remove artifact directory {task_dir}: {e}")
            
            # Clear tasks but maintain structure
            with open(self.history_file, "w", encoding="utf-8") as f:
                json.dump({"tasks": {}}, f, indent=2)
            
            return task_count
            
        except Exception as e:
            raise ValueError(f"Failed to clear task history: {str(e)}")

    def delete_task(self, task_id: str) -> bool:
        """Delete a specific task from history and remove its artifact directory.
        
        Args:
            task_id: The ID of the task to delete
            
        Returns:
            True if successful, False if task not found
            
        Raises:
            ValueError: If there is an error removing the task
        """
        if not self.history_file.exists():
            return False
            
        try:
            tasks = self._read_task_history()
            if not tasks or task_id not in tasks:
                return False
                
            # Get full task_id if only partial ID was provided
            found = False
            full_task_id = task_id
            if task_id not in tasks:
                # Try to match against short ID (first 8 chars)
                matching_tasks = [
                    tid for tid in tasks.keys() 
                    if tid.startswith(task_id) or tid[:8] == task_id
                ]
                
                if not matching_tasks:
                    return False
                    
                if len(matching_tasks) > 1:
                    raise ValueError(f"Multiple tasks match ID '{task_id}'. Please use a more specific ID.")
                    
                full_task_id = matching_tasks[0]
                found = True
            else:
                found = True
                
            if found:
                # Remove task directory
                task_dir = self.get_task_dir(full_task_id)
                if task_dir.exists():
                    try:
                        shutil.rmtree(task_dir)
                        logger.debug(f"Removed artifact directory: {task_dir}")
                    except Exception as e:
                        logger.warning(f"Failed to remove artifact directory {task_dir}: {e}")
                
                # Remove task from history
                tasks.pop(full_task_id)
                
                # Update history file
                with open(self.history_file, "w", encoding="utf-8") as f:
                    json.dump({"tasks": tasks}, f, indent=2)
                
                return True
            
            return False
            
        except Exception as e:
            raise ValueError(f"Failed to delete task: {str(e)}")
