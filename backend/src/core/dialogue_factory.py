"""Factory for creating dialogue providers.

This factory decouples dialogue provider creation from implementation details,
making it easier to add new provider types and test dialogue functionality.
"""

from typing import Any, Dict, Optional, Protocol, Union

from rich.console import Console

from src.core.dialogue_config import DialogueConfiguration, DialogueMode
from src.core.file_loader import FileLoaderProtocol


class DialogueProviderProtocol(Protocol):
    """Protocol for dialogue providers."""

    def get_next_response(self) -> str:
        """Get the next response."""
        ...

    def has_responses(self) -> bool:
        """Check if more responses are available."""
        ...

    def peek_next_response(self) -> Optional[str]:
        """Peek at the next response without consuming it."""
        ...

    def reset(self) -> None:
        """Reset the response queue."""
        ...

    def remaining_count(self) -> int:
        """Get count of remaining responses."""
        ...

    def total_count(self) -> int:
        """Get total count of responses."""
        ...

    def update_conversation(self, message: Dict[str, str]) -> None:
        """Update conversation history."""
        ...


class DialogueProviderFactory:
    """Factory for creating dialogue providers based on configuration."""

    @staticmethod
    def create_from_config(
        config: DialogueConfiguration,
        console: Optional[Console] = None,
        file_loader: Optional[FileLoaderProtocol] = None,
        artifact_manager: Optional[Any] = None,
        provider_manager: Optional[Any] = None,
    ) -> DialogueProviderProtocol:
        """Create a dialogue provider from configuration.

        Args:
            config: Dialogue configuration
            console: Optional Rich console for output
            file_loader: Optional file loader for direct mode
            artifact_manager: Optional artifact manager for LLM mode
            provider_manager: Optional provider manager for LLM mode

        Returns:
            Configured dialogue provider

        Raises:
            ValueError: If configuration mode is not supported
        """
        if config.mode == DialogueMode.DIRECT:
            from src.cli.dialogue_provider import DialogueProvider

            return DialogueProvider.from_config(
                config, console=console, file_loader=file_loader
            )

        if config.mode == DialogueMode.LLM:
            from src.cli.llm_dialogue_provider import LLMDialogueProvider

            return LLMDialogueProvider.from_config(
                config,
                console=console,
                artifact_manager=artifact_manager,
                provider_manager=provider_manager,
            )

        raise ValueError(f"Unsupported dialogue mode: {config.mode}")

    @staticmethod
    def create_from_parameters(
        params: Dict[str, Any],
        console: Optional[Console] = None,
        file_loader: Optional[FileLoaderProtocol] = None,
        artifact_manager: Optional[Any] = None,
        provider_manager: Optional[Any] = None,
    ) -> Optional[DialogueProviderProtocol]:
        """Create a dialogue provider from pipeline parameters.

        This method analyzes the parameters and determines the appropriate
        dialogue provider type to create.

        Args:
            params: Pipeline parameters
            console: Optional Rich console
            file_loader: Optional file loader
            artifact_manager: Optional artifact manager
            provider_manager: Optional provider manager

        Returns:
            Dialogue provider or None if no dialogue parameters found
        """
        # Check for direct dialogue parameter
        if "dialogue" in params:
            from src.cli.dialogue_provider import DialogueProvider

            dialogue_value = params["dialogue"]
            try:
                # Parse the dialogue parameter
                dialogue_responses = DialogueProvider.parse_dialogue_parameter(
                    dialogue_value
                )
                # Create direct dialogue provider
                return DialogueProvider(
                    dialogue_responses, console=console, file_loader=file_loader
                )
            except Exception:
                # If parsing fails, return None
                return None

        # Check for LLM mode parameters
        if params.get("dialogue_mode") == "llm" or "prompt" in params:
            # Build configuration from parameters
            config_data = {
                "dialogue_mode": "llm",
                "model": params.get("model", "gpt-4"),  # Default model
                "system_prompt": params.get(
                    "prompt",
                    "You are a helpful user responding to an AI assistant's questions.",
                ),
                "temperature": float(params.get("temperature", "0.7")),
                "max_tokens": params.get("max_tokens"),
                "greeting": params.get("greeting"),
            }

            # Create configuration
            config = DialogueConfiguration.from_dict(config_data)

            # Use factory to create provider
            return DialogueProviderFactory.create_from_config(
                config,
                console=console,
                artifact_manager=artifact_manager,
                provider_manager=provider_manager,
            )

        # No dialogue parameters found
        return None

    @staticmethod
    def create_direct_provider(
        responses: Union[str, list[str]],
        console: Optional[Console] = None,
        file_loader: Optional[FileLoaderProtocol] = None,
    ) -> DialogueProviderProtocol:
        """Create a direct dialogue provider.

        Args:
            responses: File path or list of responses
            console: Optional Rich console
            file_loader: Optional file loader

        Returns:
            Direct dialogue provider
        """
        from src.cli.dialogue_provider import DialogueProvider

        return DialogueProvider(responses, console=console, file_loader=file_loader)

    @staticmethod
    def create_llm_provider(
        prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.7,
        console: Optional[Console] = None,
        artifact_manager: Optional[Any] = None,
        provider_manager: Optional[Any] = None,
    ) -> DialogueProviderProtocol:
        """Create an LLM dialogue provider.

        Args:
            prompt: System prompt for the LLM
            model: Optional model name
            temperature: Temperature setting
            console: Optional Rich console
            artifact_manager: Optional artifact manager
            provider_manager: Optional provider manager

        Returns:
            LLM dialogue provider
        """
        from src.cli.llm_dialogue_provider import LLMDialogueProvider

        return LLMDialogueProvider(
            prompt=prompt,
            model=model,
            temperature=temperature,
            console=console,
            artifact_manager=artifact_manager,
            provider_manager=provider_manager,
        )
