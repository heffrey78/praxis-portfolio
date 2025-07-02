"""Internal types for agent plugin."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ConversationState:
    """Manages conversation state for agent sessions."""

    session_id: str
    history: List[Dict[str, Any]] = field(default_factory=list)
    context: Dict[str, Any] = field(default_factory=dict)
    turn_count: int = 0
    agent_config: Optional[Dict[str, Any]] = None

    def to_checkpoint(self) -> Dict[str, Any]:
        """Serialize for checkpoint storage."""
        return {
            "session_id": self.session_id,
            "history": self.history,
            "context": self.context,
            "turn_count": self.turn_count,
            "agent_config": self.agent_config,
        }

    @classmethod
    def from_checkpoint(cls, data: Dict[str, Any]) -> "ConversationState":
        """Restore from checkpoint data."""
        return cls(
            session_id=data.get("session_id", ""),
            history=data.get("history", []),
            context=data.get("context", {}),
            turn_count=data.get("turn_count", 0),
            agent_config=data.get("agent_config"),
        )
