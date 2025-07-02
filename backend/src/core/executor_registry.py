"""Thread-safe registry for managing active agent executors.

This module provides a global registry for storing and retrieving
agent executors during suspended pipeline executions.
"""

from __future__ import annotations

import logging
import threading
import uuid
from typing import TYPE_CHECKING, Dict, List, Optional

if TYPE_CHECKING:
    from src.core.agent_executor import AgentExecutor

logger = logging.getLogger(__name__)


class ExecutorRegistry:
    """Thread-safe registry for active executors.

    This registry allows suspended pipelines to store their executors
    and retrieve them later when resuming, ensuring that agent state
    and tools are preserved across suspension boundaries.
    """

    _executors: Dict[str, "AgentExecutor"] = {}
    _lock = threading.Lock()

    @classmethod
    def store(cls, executor: "AgentExecutor") -> str:
        """Store executor and return ID.

        Args:
            executor: The AgentExecutor to store

        Returns:
            Unique ID for retrieving the executor later
        """
        executor_id = str(uuid.uuid4())

        with cls._lock:
            cls._executors[executor_id] = executor
            count = len(cls._executors)

        logger.info(
            f"Stored executor for agent '{executor.agent.name}' "
            f"with ID {executor_id} (total: {count})"
        )

        return executor_id

    @classmethod
    def get(cls, executor_id: str) -> Optional["AgentExecutor"]:
        """Get executor by ID.

        Args:
            executor_id: The ID returned by store()

        Returns:
            The AgentExecutor if found, None otherwise
        """
        with cls._lock:
            executor = cls._executors.get(executor_id)

        if executor:
            logger.info(
                f"Retrieved executor {executor_id} for agent '{executor.agent.name}'"
            )
        else:
            logger.warning(f"Executor {executor_id} not found in registry")

        return executor

    @classmethod
    def remove(cls, executor_id: str) -> None:
        """Remove executor when done.

        Args:
            executor_id: The ID to remove
        """
        with cls._lock:
            executor = cls._executors.pop(executor_id, None)
            count = len(cls._executors)

        if executor:
            logger.info(
                f"Removed executor {executor_id} for agent '{executor.agent.name}' "
                f"(remaining: {count})"
            )
        else:
            logger.debug(f"Executor {executor_id} was not in registry")

    @classmethod
    def clear(cls) -> None:
        """Clear all executors (for testing).

        WARNING: This should only be used in tests or during shutdown.
        """
        with cls._lock:
            count = len(cls._executors)
            cls._executors.clear()

        logger.warning(f"Cleared {count} executors from registry")

    @classmethod
    def size(cls) -> int:
        """Get number of executors in registry.

        Returns:
            Number of stored executors
        """
        with cls._lock:
            return len(cls._executors)

    @classmethod
    def list_ids(cls) -> List[str]:
        """List all executor IDs (for debugging).

        Returns:
            List of all executor IDs in the registry
        """
        with cls._lock:
            return list(cls._executors.keys())
