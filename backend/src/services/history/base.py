"""Base interface for conversation history management."""
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Tuple, Optional


class ConversationHistoryManager(ABC):
    """Abstract base class for conversation history storage."""
    
    @abstractmethod
    async def load_history(
        self, session_id: str
    ) -> Tuple[List[Dict[str, Any]], Optional[str], Any]:
        """
        Load conversation history for a session.
        
        Returns:
            - List of history items
            - Last agent name (if any)
            - DeploymentContext object (or dict for now)
        """
        pass
    
    @abstractmethod
    async def save_history(
        self,
        session_id: str,
        history: List[Dict[str, Any]],
        agent_name: str,
        context: Any
    ) -> None:
        """Save conversation history for a session."""
        pass
    
    @abstractmethod
    async def clear_history(self, session_id: str) -> None:
        """Clear history for a specific session."""
        pass
    
    @abstractmethod
    async def list_sessions(self) -> List[str]:
        """List all available session IDs."""
        pass 