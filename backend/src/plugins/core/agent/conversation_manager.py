"""Manages conversation state and history for the agent plugin."""

import json
import logging
from typing import Any, Dict, List, Optional

from src.core.context import PipelineContext

from .types import ConversationState

logger = logging.getLogger(__name__)


class ConversationManager:
    """Handles conversation state persistence and management."""

    def __init__(self, step_name: str = "agent") -> None:
        """Initialize the conversation manager.

        Args:
            step_name: Name of the pipeline step for artifact paths
        """
        self.step_name = step_name

    async def load_state(
        self, context: PipelineContext, session_id: Optional[str] = None
    ) -> ConversationState:
        """Load conversation state from checkpoint or create new.

        Args:
            context: Pipeline execution context
            session_id: Optional session ID to restore

        Returns:
            ConversationState instance
        """
        # Try to load from checkpoint if resuming
        checkpoint_path = f"{self.step_name}/conversation_state.json"

        try:
            # Check if artifact exists
            artifacts = context.get("artifacts", {})
            if checkpoint_path in artifacts:
                state_json = artifacts[checkpoint_path]
                if state_json:
                    state_data = json.loads(state_json)
                    return ConversationState.from_checkpoint(state_data)

            # Try to load from artifact manager if available
            if hasattr(context, "artifact_manager") and context.artifact_manager:
                try:
                    # Get artifact path and read content
                    artifact_path = context.artifact_manager.get_artifact_path(
                        context.task_id, checkpoint_path
                    )
                    if artifact_path and artifact_path.exists():
                        state_json = artifact_path.read_text()
                        state_data = json.loads(state_json)
                        return ConversationState.from_checkpoint(state_data)
                except Exception as e:
                    # Failed to load from artifact manager - will create new state
                    logger.debug(
                        f"Could not load conversation state from artifacts: {e}"
                    )

        except Exception as e:
            # If loading fails, create new state
            logger.debug(f"Failed to load conversation state, creating new: {e}")

        # Create new conversation state
        import uuid

        return ConversationState(session_id=session_id or str(uuid.uuid4()))

    async def save_state(
        self, context: PipelineContext, state: ConversationState
    ) -> None:
        """Save conversation state to checkpoint.

        Args:
            context: Pipeline execution context
            state: Conversation state to save
        """
        state_data = state.to_checkpoint()

        # Save with proper subdir separation
        await context.save_artifact(
            "conversation_state.json",
            json.dumps(state_data, indent=2),
            subdir=self.step_name,
        )

    async def save_history(
        self, context: PipelineContext, history: List[Dict[str, Any]], session_id: str
    ) -> str:
        """Save conversation history as artifact.

        Args:
            context: Pipeline execution context
            history: Conversation history to save
            session_id: Session identifier

        Returns:
            Path to saved artifact
        """
        history_path = "conversation_history.json"

        history_data = {
            "session_id": session_id,
            "turns": history,
            "turn_count": len(history),
        }

        return await context.save_artifact(
            history_path, json.dumps(history_data, indent=2)
        )
