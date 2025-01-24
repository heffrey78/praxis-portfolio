import uuid
import os
import json
from datetime import datetime, UTC
from pathlib import Path
from typing import Dict, Any, Optional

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