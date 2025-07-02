"""Tests for AI service providers.

Test Configuration:
- OLLAMA_TEST_AVAILABILITY_TIMEOUT: Timeout for Ollama availability checks (default: 5.0 seconds)
- OLLAMA_TEST_CHAT_TIMEOUT: Timeout for Ollama chat requests (default: 30.0 seconds)

Examples:
    # Run with shorter timeouts for faster feedback
    OLLAMA_TEST_AVAILABILITY_TIMEOUT=2.0 OLLAMA_TEST_CHAT_TIMEOUT=10.0 pdm run pytest tests/test_providers.py

    # Run with longer timeouts for slower systems
    OLLAMA_TEST_AVAILABILITY_TIMEOUT=10.0 OLLAMA_TEST_CHAT_TIMEOUT=60.0 pdm run pytest tests/test_providers.py
"""

import os
from pathlib import Path
from typing import Any

import pytest

from src.core.artifact_manager import ArtifactManager
from src.core.context import PipelineContext
from src.core.providers import OllamaChatProvider, ServiceRegistry
from src.core.providers.errors import (
    AuthenticationError,
    InvalidRequestError,
    ModelNotFoundError,
    ServiceUnavailableError,
)
from src.core.providers.openai import OpenAIChatProvider
from src.plugins.plugin_base import PluginBase

# Test configuration - can be overridden via environment variables
OLLAMA_AVAILABILITY_TIMEOUT = float(
    os.getenv("OLLAMA_TEST_AVAILABILITY_TIMEOUT", "5.0")
)
OLLAMA_CHAT_TIMEOUT = float(os.getenv("OLLAMA_TEST_CHAT_TIMEOUT", "30.0"))


@pytest.fixture()
def config_path():
    """Path to test provider config."""
    return Path(__file__).parent.parent / "src" / "config" / "providers.yaml"


@pytest.fixture()
def artifact_manager(tmp_path: str) -> ArtifactManager:
    """Create artifact manager for testing."""
    return ArtifactManager(tmp_path)


@pytest.fixture()
def service_registry(config_path: Path):
    """Initialize service registry with test config."""
    registry = ServiceRegistry()
    registry.load_config(config_path)
    return registry


@pytest.fixture()
def context(artifact_manager: ArtifactManager):
    """Create test context."""
    return PipelineContext("test_task", artifact_manager)


# Test helper class - not a test class itself
class HelperPlugin(PluginBase):
    """Helper plugin implementation for testing."""

    async def run(self, context: PipelineContext) -> None:
        pass


def test_service_registry_initialization(service_registry: ServiceRegistry):
    """Test service registry loads providers correctly."""
    # Get default chat provider (should be OpenAI)
    chat_provider = service_registry.get_chat_provider()
    assert isinstance(chat_provider, OpenAIChatProvider)


def test_provider_registration(service_registry: ServiceRegistry):
    """Test provider registration and retrieval."""
    # Get specific providers
    openai = service_registry.get_chat_provider("openai")
    assert isinstance(openai, OpenAIChatProvider)

    ollama = service_registry.get_chat_provider("ollama")
    assert isinstance(ollama, OllamaChatProvider)


def test_supported_models():
    """Test provider supported models."""
    openai = OpenAIChatProvider()
    assert "gpt-4o" in openai.supported_models
    assert "gpt-3.5-turbo" in openai.supported_models

    ollama = OllamaChatProvider()
    assert "llama2" in ollama.supported_models
    assert "mistral" in ollama.supported_models


@pytest.mark.integration()
@pytest.mark.asyncio()
async def test_openai_chat():
    """Test OpenAI chat completion."""
    if not os.getenv("OPENAI_API_KEY"):
        pytest.skip("OpenAI API key not set")

    provider = OpenAIChatProvider({"api_key": os.getenv("OPENAI_API_KEY")})

    messages = [{"role": "user", "content": "Say hello!"}]

    response: dict[str, Any] = await provider.chat(messages)
    assert "content" in response
    assert "role" in response
    assert response["role"] == "assistant"
    assert len(response["content"]) > 0


@pytest.mark.integration()
@pytest.mark.asyncio()
async def test_ollama_chat():
    """Test Ollama chat completion (integration test)."""
    import asyncio

    provider = OllamaChatProvider()

    try:
        # Pre-check if Ollama service is available with configurable timeout
        is_available = await asyncio.wait_for(
            provider.is_available(), timeout=OLLAMA_AVAILABILITY_TIMEOUT
        )
        if not is_available:
            pytest.skip("Ollama server not running or not accessible")

        # Check if any models are available with configurable timeout
        available_models = await asyncio.wait_for(
            provider.get_available_models(), timeout=OLLAMA_AVAILABILITY_TIMEOUT
        )
        if not available_models:
            pytest.skip("No Ollama models available")

    except asyncio.TimeoutError:
        pytest.skip(
            f"Ollama server not responding within {OLLAMA_AVAILABILITY_TIMEOUT} seconds"
        )

    messages = [{"role": "user", "content": "Say hello!"}]

    try:
        # Use the first available model to ensure we have a valid model
        # Allow configurable timeout for the actual chat
        response: dict[str, Any] = await asyncio.wait_for(
            provider.chat(messages, model=available_models[0]),
            timeout=OLLAMA_CHAT_TIMEOUT,
        )
        assert "content" in response
        assert "role" in response
        assert response["role"] == "assistant"
        assert len(response["content"]) > 0
    except asyncio.TimeoutError:
        pytest.skip(
            f"Ollama chat request timed out after {OLLAMA_CHAT_TIMEOUT} seconds"
        )
    except (ValueError, ServiceUnavailableError, ModelNotFoundError) as e:
        # If we still get errors after pre-checks, skip the test
        pytest.skip(f"Ollama service error: {str(e)}")


@pytest.mark.asyncio()
async def test_ollama_chat_mocked():
    """Test Ollama chat completion with mocked responses (unit test)."""
    from unittest.mock import AsyncMock, MagicMock, patch

    provider = OllamaChatProvider()

    # Mock the HTTP response
    mock_response = MagicMock()
    mock_response.status = 200
    mock_response.json = AsyncMock(
        return_value={"response": "Hello! How can I help you?", "eval_count": 10}
    )

    # Mock the session context manager
    mock_session_instance = MagicMock()
    mock_session_instance.__aenter__ = AsyncMock(return_value=mock_session_instance)
    mock_session_instance.__aexit__ = AsyncMock(return_value=None)

    # Mock the post context manager
    mock_post_cm = MagicMock()
    mock_post_cm.__aenter__ = AsyncMock(return_value=mock_response)
    mock_post_cm.__aexit__ = AsyncMock(return_value=None)
    mock_session_instance.post.return_value = mock_post_cm

    # Mock the ClientSession constructor
    with patch("aiohttp.ClientSession", return_value=mock_session_instance):
        messages = [{"role": "user", "content": "Say hello!"}]
        response = await provider.chat(messages)

        assert "content" in response
        assert "role" in response
        assert response["role"] == "assistant"
        assert response["content"] == "Hello! How can I help you?"
        assert "usage" in response
        assert response["usage"]["total_tokens"] == 10


@pytest.mark.asyncio()
async def test_ollama_availability_check():
    """Test Ollama availability check method."""
    from unittest.mock import AsyncMock, MagicMock, patch

    provider = OllamaChatProvider()

    # Test when service is available
    mock_response = MagicMock()
    mock_response.status = 200

    # Mock the session context manager
    mock_session_instance = MagicMock()
    mock_session_instance.__aenter__ = AsyncMock(return_value=mock_session_instance)
    mock_session_instance.__aexit__ = AsyncMock(return_value=None)

    # Mock the get context manager
    mock_get_cm = MagicMock()
    mock_get_cm.__aenter__ = AsyncMock(return_value=mock_response)
    mock_get_cm.__aexit__ = AsyncMock(return_value=None)
    mock_session_instance.get.return_value = mock_get_cm

    with patch("aiohttp.ClientSession", return_value=mock_session_instance):
        is_available = await provider.is_available()
        assert is_available is True

    # Test when service is not available (connection error)
    mock_session_instance.get.side_effect = Exception("Connection refused")

    with patch("aiohttp.ClientSession", return_value=mock_session_instance):
        is_available = await provider.is_available()
        assert is_available is False


@pytest.mark.integration()
@pytest.mark.asyncio()
async def test_ollama_availability_real():
    """Test real Ollama availability check with timeout."""
    import asyncio

    provider = OllamaChatProvider()

    try:
        # Check availability with a short timeout - should complete quickly
        is_available = await asyncio.wait_for(provider.is_available(), timeout=3.0)
        # This test passes regardless of whether Ollama is available
        # It just verifies the availability check completes quickly
        assert isinstance(is_available, bool)
    except asyncio.TimeoutError:
        pytest.fail(
            "Ollama availability check took longer than 3 seconds - this suggests a network issue"
        )


def test_invalid_provider(service_registry: ServiceRegistry):
    """Test error handling for invalid providers."""
    with pytest.raises(ValueError, match="invalid"):
        service_registry.get_chat_provider("invalid")


def test_missing_default(config_path: Path):
    """Test error handling for missing defaults."""
    # Create registry without loading config
    registry = ServiceRegistry()

    with pytest.raises(ValueError, match="No default chat provider configured"):
        registry.get_chat_provider()


@pytest.mark.asyncio()
async def test_context_provider_integration(
    context: PipelineContext, service_registry: ServiceRegistry
):
    """Test provider integration with context."""
    # Get provider
    provider = service_registry.get_chat_provider("openai")

    # Set in context
    context.set_provider(provider, "gpt-4o")

    # Verify provider and model
    assert context.has_provider
    assert context.get_provider() == provider
    assert context.get_model() == "gpt-4o"

    # Test context copying
    new_context = context.copy()
    assert new_context.has_provider
    assert new_context.get_provider() == provider
    assert new_context.get_model() == "gpt-4o"


@pytest.mark.asyncio()
async def test_plugin_provider_integration(
    context: PipelineContext, service_registry: ServiceRegistry
):
    """Test provider integration with plugins."""
    # Configure context with provider
    provider = service_registry.get_chat_provider("openai")
    context.set_provider(provider, "gpt-4o")

    # Create helper plugin
    plugin = HelperPlugin()

    # Test provider access
    retrieved_provider = await plugin.get_provider(context)
    assert retrieved_provider == provider

    # Test chat functionality
    messages = [{"role": "user", "content": "Test"}]
    try:
        response = await plugin.chat(context, messages)
        assert "content" in response
        assert "role" in response
    except (AuthenticationError, InvalidRequestError) as e:
        if "api key" in str(e).lower():
            pytest.skip("OpenAI API key not configured")
        raise

    # Test error when no provider set
    empty_context = PipelineContext("test_task", context.artifact_manager)
    with pytest.raises(ValueError, match="No AI provider configured"):
        await plugin.get_provider(empty_context)


@pytest.mark.asyncio()
async def test_provider_model_validation(
    context: PipelineContext, service_registry: ServiceRegistry
):
    """Test model validation in provider configuration."""
    provider = service_registry.get_chat_provider("openai")

    # Valid model
    context.set_provider(provider, "gpt-4")
    assert context.get_model() == "gpt-4"

    # Invalid model should still set but fail on use
    context.set_provider(provider, "invalid-model")

    # Try to use the invalid model - this should fail
    try:
        await provider.chat(
            [{"role": "user", "content": "Test"}], model=context.get_model()
        )
        # If we get here without an exception, the test should fail
        pytest.fail(
            "Expected InvalidRequestError or AuthenticationError but none was raised"
        )
    except AuthenticationError as e:
        # Handle cases where no API key is configured
        if "api key" in str(e).lower():
            pytest.skip("OpenAI API key not configured")
        else:
            # Re-raise if it's a different authentication error
            raise
    except InvalidRequestError:
        # This is expected for an invalid model - no need to assert on exception content
        pass
