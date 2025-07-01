"""File-based conversation history manager."""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from src.core.async_utils import AsyncFileOps, AsyncJsonOps

from .base import ConversationHistoryManager

logger = logging.getLogger(__name__)


class FileHistoryManager(ConversationHistoryManager):
    """Stores conversation history in JSON files."""

    def __init__(self, base_path: Path) -> None:
        """
        Initialize file history manager.

        Args:
            base_path: Base directory for storing history files
        """
        self.base_path = Path(base_path)
        # Don't create directory in __init__ - do it asynchronously when needed

    def _get_session_file(self, session_id: str) -> Path:
        """Get the file path for a session."""
        return self.base_path / f"{session_id}_history.json"

    async def load_history(
        self, session_id: str
    ) -> Tuple[List[Dict[str, Any]], Optional[str], Any]:
        """Load history from JSON file."""
        # Ensure base directory exists
        await AsyncFileOps.mkdir(self.base_path, parents=True, exist_ok=True)

        file_path = self._get_session_file(session_id)

        if not await AsyncFileOps.exists(file_path):
            # Return empty history with new context
            return [], None, {"session_id": session_id, "state": "initial"}

        try:
            data = await AsyncJsonOps.load_from_file(file_path)

            history = data.get("history", [])
            last_agent = data.get("last_agent_name")
            context = data.get("context", {"session_id": session_id})

            return history, last_agent, context

        except (json.JSONDecodeError, IOError) as e:
            logger.error(f"Error loading history from {file_path}: {e}")
            return [], None, {"session_id": session_id, "state": "initial"}

    async def save_history(
        self,
        session_id: str,
        history: List[Dict[str, Any]],
        agent_name: str,
        context: Any,
    ) -> None:
        """Save history to JSON file."""
        # Ensure base directory exists
        await AsyncFileOps.mkdir(self.base_path, parents=True, exist_ok=True)

        file_path = self._get_session_file(session_id)

        data = {
            "session_id": session_id,
            "history": history,
            "last_agent_name": agent_name,
            "context": context,
        }

        try:
            await AsyncJsonOps.dump_to_file(data, file_path, indent=2)
        except IOError as e:
            logger.error(f"Error saving history to {file_path}: {e}")
            raise

    async def clear_history(self, session_id: str) -> None:
        """Delete history file for a session."""
        file_path = self._get_session_file(session_id)
        if await AsyncFileOps.exists(file_path):
            await AsyncFileOps.unlink(file_path)

    async def list_sessions(self) -> List[str]:
        """List all session IDs with saved history."""
        # Ensure base directory exists
        await AsyncFileOps.mkdir(self.base_path, parents=True, exist_ok=True)

        sessions = []
        file_paths = await AsyncFileOps.glob(str(self.base_path / "*_history.json"))
        for file_path in file_paths:
            session_id = file_path.stem.replace("_history", "")
            sessions.append(session_id)
        return sessions
