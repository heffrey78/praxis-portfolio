"""Context for managing pipeline suspension state."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class SuspendContext:
    """Context for managing pipeline suspension requests and state."""

    # Steps requesting suspension
    suspended_steps: List[str] = field(default_factory=list)

    # Suspension metadata per step
    suspend_data: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    suspend_reasons: Dict[str, str] = field(default_factory=dict)

    # Checkpoint info after creation
    checkpoint_id: Optional[str] = None
    checkpoint_path: Optional[str] = None

    def request_suspend(
        self,
        step_name: str,
        reason: str = "User requested suspension",
        data: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Request suspension from a specific step."""
        if step_name not in self.suspended_steps:
            self.suspended_steps.append(step_name)

        self.suspend_reasons[step_name] = reason
        if data:
            self.suspend_data[step_name] = data

    def is_suspension_requested(self) -> bool:
        """Check if any step has requested suspension."""
        return len(self.suspended_steps) > 0

    def get_suspension_info(self) -> Dict[str, Any]:
        """Get all suspension information."""
        return {
            "suspended_steps": self.suspended_steps,
            "suspend_data": self.suspend_data,
            "suspend_reasons": self.suspend_reasons,
            "checkpoint_id": self.checkpoint_id,
            "checkpoint_path": self.checkpoint_path,
        }
