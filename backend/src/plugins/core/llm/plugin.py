"""LLM plugin for general-purpose language model interactions."""

import asyncio
from typing import Any, Dict, Optional, cast

from src.core.context import PipelineContext
from src.core.errors import PluginError, PluginExecutionError
from src.plugins.plugin_base import PluginBase

from .models import LLMConfig, LLMInput, LLMOutput
from .types import ChatRequest, ChatResponse
from .utils import format_messages_for_api, prepare_messages


class LLMPlugin(PluginBase):
    """Plugin for interacting with language models.

    Provides a generic interface for chat-based LLM interactions,
    supporting multiple providers and configurations.
    """

    name = "llm"
    description = "General-purpose language model interactions"
    version = "1.0.0"

    InputModel = LLMInput
    OutputModel = LLMOutput
    ConfigModel = LLMConfig

    def __init__(
        self,
        artifact_manager: Optional[Any] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None,
    ) -> None:
        """Initialize the LLM plugin.

        Args:
            artifact_manager: Manager for saving/loading artifacts
            config: Plugin configuration
            provider_manager: Provider manager for AI services
        """
        super().__init__(artifact_manager, config, provider_manager)

    async def run(
        self,
        context: PipelineContext,
    ) -> LLMOutput:
        """Execute LLM chat interaction.

        Args:
            context: Pipeline execution context

        Returns:
            LLMOutput with response and metadata

        Raises:
            PluginExecutionError: If chat fails
        """
        config = cast(LLMConfig, self.config)

        # Extract inputs from context
        inputs = context.get("llm", {})
        if not isinstance(inputs, dict):
            raise PluginExecutionError("Invalid inputs for LLM plugin")

        messages = inputs.get("messages", [])
        if not messages:
            raise PluginExecutionError("No messages provided for LLM plugin")

        system_prompt = inputs.get("system_prompt")

        # Prepare messages
        prepared_messages = prepare_messages(messages, system_prompt)

        # Create chat request
        request = ChatRequest(
            messages=prepared_messages,
            temperature=config.temperature,
            model=config.model,
            response_format=config.response_format,
            max_tokens=config.max_tokens,
            system_prompt=system_prompt,
        )

        # Execute chat with timeout and retries
        try:
            response = await self._execute_chat_with_retries(context, request, config)

            return LLMOutput(
                response=response.content,
                model_used=response.model_used,
                tokens_used=response.tokens_used,
                finish_reason=response.finish_reason,
                metadata=response.metadata or {},
            )

        except asyncio.TimeoutError as e:
            raise PluginExecutionError(
                f"LLM request timed out after {config.timeout} seconds"
            ) from e
        except Exception as e:
            if isinstance(e, PluginError):
                raise
            raise PluginExecutionError(f"LLM chat failed: {str(e)}") from e

    async def _execute_chat_with_retries(
        self, context: PipelineContext, request: ChatRequest, config: LLMConfig
    ) -> ChatResponse:
        """Execute chat with retry logic.

        Args:
            request: Chat request
            config: Plugin configuration

        Returns:
            Chat response

        Raises:
            PluginExecutionError: If all retries fail
        """
        last_error: Optional[Exception] = None

        for attempt in range(config.retry_count + 1):
            try:
                # Use the inherited chat method with timeout
                response = await asyncio.wait_for(
                    self._execute_single_chat(context, request, config),
                    timeout=config.timeout,
                )
                return response

            except asyncio.TimeoutError:
                raise  # Don't retry timeouts

            except Exception as e:
                last_error = e
                if attempt < config.retry_count:
                    await asyncio.sleep(2**attempt)  # Exponential backoff
                    continue

        # All retries failed
        raise PluginExecutionError(
            f"All {config.retry_count + 1} attempts failed. Last error: {last_error}"
        ) from last_error

    async def _execute_single_chat(
        self, context: PipelineContext, request: ChatRequest, config: LLMConfig
    ) -> ChatResponse:
        """Execute a single chat request.

        Args:
            request: Chat request
            config: Plugin configuration

        Returns:
            Chat response

        Raises:
            PluginExecutionError: If chat fails
        """
        # Format messages for API
        api_messages = format_messages_for_api(request.messages)

        # Use the inherited chat method
        response = await self.chat(
            context,
            api_messages,
            temperature=request.temperature,
            response_format=request.response_format,
            model_name=request.model,
        )

        # Extract response details
        if isinstance(response, str):
            # Simple string response
            return ChatResponse(
                content=response,
                model_used=config.model or "unknown",
                tokens_used=None,
                finish_reason="stop",
            )

        if isinstance(response, dict):
            # Structured response
            return ChatResponse(
                content=response.get("content", ""),
                model_used=response.get("model", config.model or "unknown"),
                tokens_used=response.get("usage", {}).get("total_tokens"),
                finish_reason=response.get("finish_reason", "stop"),
                metadata=response.get("metadata", {}),
            )

        raise PluginExecutionError(
            f"Unexpected response type from chat: {type(response).__name__}"
        )

    @classmethod
    def get_config_schema(cls) -> Dict[str, Any]:
        """Get configuration schema for the plugin.

        Returns:
            JSON schema for configuration
        """
        return cls.ConfigModel.model_json_schema()

    @classmethod
    def get_input_schema(cls) -> Dict[str, Any]:
        """Get input schema for the plugin.

        Returns:
            JSON schema for inputs
        """
        return cls.InputModel.model_json_schema()

    @classmethod
    def get_output_schema(cls) -> Dict[str, Any]:
        """Get output schema for the plugin.

        Returns:
            JSON schema for outputs
        """
        return cls.OutputModel.model_json_schema()
