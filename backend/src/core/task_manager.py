import uuid
import json
import shutil
from datetime import datetime, UTC
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple

class TaskManager:
    def __init__(self, base_dir: str):
        self.base_dir = Path(base_dir)
        self.history_file = self.base_dir / "task_history.json"
        self._ensure_base_dir()
    
    def _ensure_base_dir(self) -> None:
        """Ensure the base directory exists."""
        self.base_dir.mkdir(parents=True, exist_ok=True)
    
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
            "status": "created"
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
        return {
            "id": task_id[:8],
            "full_id": task_id,
            "pipeline_id": task["pipeline_id"],
            "created_at": created_at.strftime("%b %d, %Y %H:%M"),
            "params": task.get("params", {}),
            "status": task.get("status", "unknown"),
            "error": task.get("error")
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
