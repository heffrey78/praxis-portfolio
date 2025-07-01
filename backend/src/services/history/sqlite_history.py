"""SQLite-based conversation history manager."""

import json
import logging
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

from .base import ConversationHistoryManager

logger = logging.getLogger(__name__)


class SQLiteHistoryManager(ConversationHistoryManager):
    """Stores conversation history in SQLite database."""

    def __init__(self, db_path: str = "conversation_history.db") -> None:
        """Initialize SQLite history manager."""
        self.db_path = db_path
        self.conn: Optional[sqlite3.Connection] = None
        self.cursor: Optional[sqlite3.Cursor] = None
        self._init_db()

    def _init_db(self) -> None:
        """Initialize the SQLite database connection and table."""
        try:
            self.conn = sqlite3.connect(self.db_path)
            self.cursor = self.conn.cursor()
            self.cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS conversation_history (
                    session_id TEXT PRIMARY KEY,
                    message_history_json TEXT,
                    last_agent_name TEXT,
                    deployment_context_json TEXT NULL,
                    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            self.conn.commit()
            logger.info(f"Database initialized successfully at {self.db_path}")
        except sqlite3.Error as e:
            logger.error(f"Error initializing database: {e}")
            if self.conn:
                self.conn.close()

    async def load_history(
        self, session_id: str
    ) -> Tuple[List[Dict[str, Any]], Optional[str], Any]:
        """Load conversation history from database."""
        if not self.cursor:
            logger.error("Database connection not available for loading.")
            return [], None, {"session_id": session_id}

        try:
            self.cursor.execute(
                "SELECT message_history_json, last_agent_name, deployment_context_json FROM conversation_history WHERE session_id = ?",
                (session_id,),
            )
            row = self.cursor.fetchone()

            if row:
                history_json, last_agent_name, context_json = row
                history_list = []
                context_obj = None

                # Load history
                try:
                    history_list = json.loads(history_json or "[]")
                    if not isinstance(history_list, list):
                        logger.warning(
                            f"Invalid history format for {session_id}. Resetting history."
                        )
                        history_list = []
                except json.JSONDecodeError:
                    logger.error(
                        f"Error decoding history JSON for {session_id}. Resetting history."
                    )
                    history_list = []

                # Load context
                if context_json:
                    try:
                        context_obj = json.loads(context_json)
                    except json.JSONDecodeError as e:
                        logger.error(
                            f"Error decoding context JSON for {session_id}: {e}. Creating new context."
                        )
                        context_obj = {"session_id": session_id}
                else:
                    context_obj = {"session_id": session_id}

                return history_list, last_agent_name, context_obj
            return [], None, {"session_id": session_id}

        except sqlite3.Error as e:
            logger.error(f"Error loading history/context for {session_id}: {e}")
            return [], None, {"session_id": session_id}

    async def save_history(
        self,
        session_id: str,
        history: List[Dict[str, Any]],
        agent_name: str,
        context: Any,
    ) -> None:
        """Save conversation history to database."""
        if not self.conn or not self.cursor:
            logger.error("Database connection not available for saving.")
            return

        try:
            history_json = json.dumps(history)
            context_json = json.dumps(context)

            self.cursor.execute(
                """
                INSERT OR REPLACE INTO conversation_history
                (session_id, message_history_json, last_agent_name, deployment_context_json, last_updated)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                """,
                (session_id, history_json, agent_name, context_json),
            )
            self.conn.commit()

        except (sqlite3.Error, Exception) as e:
            logger.error(f"Error saving history/context for {session_id}: {e}")
            raise

    async def clear_history(self, session_id: str) -> None:
        """Clear history for a specific session."""
        if not self.cursor or not self.conn:
            return

        try:
            self.cursor.execute(
                "DELETE FROM conversation_history WHERE session_id = ?", (session_id,)
            )
            self.conn.commit()
        except sqlite3.Error as e:
            logger.error(f"Error clearing history for {session_id}: {e}")

    async def list_sessions(self) -> List[str]:
        """List all available session IDs."""
        if not self.cursor:
            return []

        try:
            self.cursor.execute("SELECT session_id FROM conversation_history")
            return [row[0] for row in self.cursor.fetchall()]
        except sqlite3.Error:
            return []

    def __del__(self) -> None:
        """Ensure database connection is closed."""
        if hasattr(self, "conn") and self.conn:
            logger.info("Closing database connection.")
            self.conn.close()
