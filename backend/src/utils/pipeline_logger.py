from src.logger import get_logger
import json
from typing import Dict, Any, Optional

logger = get_logger()

def log_pipeline_status(task_id: str, status: str, step: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
    """Log pipeline status changes with structured data"""
    log_data = {
        "task_id": task_id,
        "status": status,
        "step": step,
    }
    if details:
        log_data.update(details)
    logger.info(f"[Pipeline Status] {json.dumps(log_data)}")

def log_artifact_creation(task_id: str, artifact_path: str, size: int):
    """Log when artifacts are created"""
    log_data = {
        "task_id": task_id,
        "artifact": artifact_path,
        "size": size
    }
    logger.info(f"[Pipeline Artifact] {json.dumps(log_data)}") 