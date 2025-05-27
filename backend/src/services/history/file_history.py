"""File-based conversation history manager."""
import json
import os
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
from .base import ConversationHistoryManager


class FileHistoryManager(ConversationHistoryManager):
    """Stores conversation history in JSON files."""
    
    def __init__(self, base_path: Path):
        """
        Initialize file history manager.
        
        Args:
            base_path: Base directory for storing history files
        """
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
    
    def _get_session_file(self, session_id: str) -> Path:
        """Get the file path for a session."""
        return self.base_path / f"{session_id}_history.json"
    
    async def load_history(
        self, session_id: str
    ) -> Tuple[List[Dict[str, Any]], Optional[str], Any]:
        """Load history from JSON file."""
        file_path = self._get_session_file(session_id)
        
        if not file_path.exists():
            # Return empty history with new context
            return [], None, {"session_id": session_id, "state": "initial"}
        
        try:
            with open(file_path, 'r') as f:
                data = json.load(f)
            
            history = data.get("history", [])
            last_agent = data.get("last_agent_name")
            context = data.get("context", {"session_id": session_id})
            
            return history, last_agent, context
        
        except (json.JSONDecodeError, IOError) as e:
            print(f"Error loading history from {file_path}: {e}")
            return [], None, {"session_id": session_id, "state": "initial"}
    
    async def save_history(
        self,
        session_id: str,
        history: List[Dict[str, Any]],
        agent_name: str,
        context: Any
    ) -> None:
        """Save history to JSON file."""
        file_path = self._get_session_file(session_id)
        
        data = {
            "session_id": session_id,
            "history": history,
            "last_agent_name": agent_name,
            "context": context
        }
        
        try:
            with open(file_path, 'w') as f:
                json.dump(data, f, indent=2)
        except IOError as e:
            print(f"Error saving history to {file_path}: {e}")
            raise
    
    async def clear_history(self, session_id: str) -> None:
        """Delete history file for a session."""
        file_path = self._get_session_file(session_id)
        if file_path.exists():
            file_path.unlink()
    
    async def list_sessions(self) -> List[str]:
        """List all session IDs with saved history."""
        sessions = []
        for file_path in self.base_path.glob("*_history.json"):
            session_id = file_path.stem.replace("_history", "")
            sessions.append(session_id)
        return sessions 