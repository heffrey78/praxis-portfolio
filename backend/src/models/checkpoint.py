"""Checkpoint models for pipeline state persistence."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class PipelineCheckpoint(BaseModel):
    """Represents a saved pipeline execution state."""

    checkpoint_id: str = Field(..., description="Unique checkpoint identifier")
    task_id: str = Field(..., description="Task ID this checkpoint belongs to")
    pipeline_id: str = Field(..., description="Pipeline identifier")
    created_at: datetime = Field(..., description="When checkpoint was created")
    expires_at: datetime = Field(..., description="When checkpoint expires")

    # Execution state
    suspended_at_steps: List[str] = Field(
        default_factory=list, description="Steps where suspension was requested"
    )
    suspend_data: Dict[str, Dict[str, Any]] = Field(
        default_factory=dict, description="Step-specific suspension data"
    )
    suspend_reasons: Dict[str, str] = Field(
        default_factory=dict, description="Reasons for suspension per step"
    )

    # Serialized state references
    dag_state_path: str = Field(..., description="Path to serialized DAG state")
    context_path: str = Field(..., description="Path to serialized context")
    large_objects: Dict[str, str] = Field(
        default_factory=dict, description="Paths to large serialized objects"
    )

    # Resume tracking
    resume_started: bool = Field(
        default=False, description="Whether resume has been started"
    )
    resume_started_at: Optional[datetime] = Field(
        default=None, description="When resume was started"
    )
    resume_completed: bool = Field(
        default=False, description="Whether resume has completed"
    )
    resume_completed_at: Optional[datetime] = Field(
        default=None, description="When resume was completed"
    )

    # Metadata
    version: str = Field(default="1.0", description="Checkpoint format version")
    metadata: Dict[str, Any] = Field(
        default_factory=dict, description="Additional metadata"
    )

    def is_expired(self) -> bool:
        """Check if checkpoint has expired."""
        return datetime.now(timezone.utc) > self.expires_at

    def is_resuming(self) -> bool:
        """Check if checkpoint is currently being resumed."""
        return self.resume_started and not self.resume_completed
