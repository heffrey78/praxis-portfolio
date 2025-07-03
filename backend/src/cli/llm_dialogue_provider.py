"""LLM-based dialogue provider for automated agent pipeline testing."""

import asyncio
import logging
import os
import tempfile
from typing import Any, Dict, List, Optional

from rich.console import Console

from src.core.artifact_manager import ArtifactManager
from src.core.context import PipelineContext
from src.core.dialogue_config import DialogueConfiguration, DialogueMode
from src.core.errors import PluginExecutionError
from src.core.type_registry import create_type_registry
from src.plugins.core.llm.models import LLMInput
from src.plugins.core.llm.plugin import LLMPlugin

logger = logging.getLogger(__name__)


class LLMDialogueProvider:
    """Provides LLM-generated dialogue responses for automated agent testing.

    Uses the LLM plugin to generate contextually appropriate responses
    based on the conversation history and a provided prompt.

    This class provides both synchronous and asynchronous interfaces:
    - get_next_response(): For synchronous contexts (will raise if called from async)
    - get_next_response_async(): For asynchronous contexts

    This design avoids complex async/sync boundary workarounds and follows
    Python best practices for libraries that need to support both paradigms.
    """

    def __init__(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        console: Optional[Console] = None,
        artifact_manager: Optional[Any] = None,
        provider_manager: Optional[Any] = None,
    ) -> None:
        """Initialize LLM dialogue provider.

        Args:
            prompt: System prompt that defines how the LLM should respond
            model: Optional model name to use (defaults to provider's default)
            temperature: Temperature for response generation (0-2)
            console: Optional Rich console for output formatting
            artifact_manager: Manager for saving/loading artifacts
            provider_manager: Provider manager for AI services
        """
        self.console = console or Console()
        self.prompt = prompt
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.conversation_history: List[Dict[str, str]] = []

        # Initialize LLM plugin with config
        config_dict = {
            "model": model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "timeout": 60,  # Shorter timeout for interactive use
            "retry_count": 1,  # Fewer retries for responsiveness
        }
        # Remove None values
        config_dict = {k: v for k, v in config_dict.items() if v is not None}

        self.llm_plugin = LLMPlugin(
            artifact_manager=artifact_manager,
            config=config_dict,
            provider_manager=provider_manager,
        )

        logger.info(
            f"Initialized LLM dialogue provider with model: {model or 'default'}"
        )

    async def _get_next_response_async(self) -> str:
        """Async implementation of get_next_response.

        Returns:
            The generated response string

        Raises:
            PluginExecutionError: If LLM generation fails
        """
        # Build messages for LLM including conversation history
        messages = self.conversation_history.copy()

        # The last message should be from the agent/assistant asking a question
        if not messages or messages[-1]["role"] != "assistant":
            raise PluginExecutionError(
                "Expected last message to be from assistant (agent's question)"
            )

        # Generate response using LLM
        try:
            # Create minimal pipeline context
            artifact_manager = getattr(
                self.llm_plugin, "_artifact_manager", None
            ) or ArtifactManager(
                base_dir=os.path.join(tempfile.gettempdir(), "llm_dialogue")
            )
            context = PipelineContext(
                task_id="llm-dialogue",
                artifact_manager=artifact_manager,
                type_registry=create_type_registry(),
            )

            # Set up context for LLM plugin
            llm_input = LLMInput(messages=messages, system_prompt=self.prompt)
            context["llm"] = {
                "messages": llm_input.messages,
                "system_prompt": llm_input.system_prompt,
            }

            # Run the LLM plugin (always async)
            result = await self.llm_plugin.run(context)
            response = result.response

            # Add user response to history
            self.conversation_history.append({"role": "user", "content": response})

            # Display the response as if it was typed by user
            if self.console:
                self.console.print(f"[cyan]> {response}[/cyan]")

            logger.debug(f"Generated LLM response: {response[:100]}...")
            return response

        except Exception as e:
            logger.error(f"Failed to generate LLM response: {e}")
            raise PluginExecutionError(f"LLM generation failed: {str(e)}") from e

    def get_next_response(self) -> str:
        """Get the next response from the LLM (synchronous).

        This method should only be called from synchronous contexts.
        For async contexts, use get_next_response_async() instead.

        Returns:
            The generated response string

        Raises:
            PluginExecutionError: If LLM generation fails
            RuntimeError: If called from an async context
        """
        try:
            # Check if we're in an async context
            asyncio.get_running_loop()
            # If we get here, we're in an async context
            raise RuntimeError(
                "get_next_response() cannot be called from async context. "
                "Use await get_next_response_async() instead."
            )
        except RuntimeError as e:
            if "no running event loop" in str(e):
                # No running loop - we're in sync context, safe to proceed
                return asyncio.run(self._get_next_response_async())
            # Re-raise the error about being in async context
            raise

    async def get_next_response_async(self) -> str:
        """Get the next response from the LLM (asynchronous).

        This is the async version of get_next_response() for use in async contexts.

        Returns:
            The generated response string

        Raises:
            PluginExecutionError: If LLM generation fails
        """
        return await self._get_next_response_async()

    def has_responses(self) -> bool:
        """Check if more responses are available.

        Returns:
            Always True for LLM provider (can generate indefinitely)
        """
        return True

    def peek_next_response(self) -> Optional[str]:
        """Peek at the next response without consuming it.

        Returns:
            None (peeking not supported for LLM generation)
        """
        return None

    def reset(self) -> None:
        """Reset the conversation history."""
        self.conversation_history.clear()
        logger.debug("Reset LLM dialogue provider conversation history")

    def remaining_count(self) -> int:
        """Get count of remaining responses.

        Returns:
            -1 to indicate unlimited responses
        """
        return -1

    def total_count(self) -> int:
        """Get total count of responses.

        Returns:
            -1 to indicate unlimited responses
        """
        return -1

    def update_conversation(self, message: Dict[str, str]) -> None:
        """Update conversation history with a new message.

        Args:
            message: Message dict with 'role' and 'content' keys
        """
        self.conversation_history.append(message)
        logger.debug(f"Added {message['role']} message to conversation history")

    @classmethod
    def from_config(
        cls,
        config: DialogueConfiguration,
        console: Optional[Console] = None,
        artifact_manager: Optional[Any] = None,
        provider_manager: Optional[Any] = None,
    ) -> "LLMDialogueProvider":
        """Create LLM dialogue provider from configuration.

        Args:
            config: Dialogue configuration
            console: Optional Rich console
            artifact_manager: Manager for saving/loading artifacts
            provider_manager: Provider manager for AI services

        Returns:
            Configured LLM dialogue provider

        Raises:
            ValueError: If configuration is invalid for LLM mode
        """
        if config.mode != DialogueMode.LLM:
            raise ValueError(
                f"LLMDialogueProvider requires LLM mode, got {config.mode}"
            )

        if config.system_prompt is None:
            raise ValueError("Configuration missing required 'system_prompt' parameter")

        return cls(
            prompt=config.system_prompt,
            model=config.model,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            console=console,
            artifact_manager=artifact_manager,
            provider_manager=provider_manager,
        )
