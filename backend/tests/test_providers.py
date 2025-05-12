"""Tests for AI service providers."""

import os
import pytest
from pathlib import Path
from typing import Dict, List

from src.core.providers import (
    ServiceRegistry,
    ChatProvider,
    TranscriptionService,
    EmbeddingService,
    OpenAIChatProvider,
    WhisperTranscriptionService,
    OllamaChatProvider
)
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager
from src.plugins.plugin_base import PluginBase
from src.core.providers.openai import OpenAIChatProvider
from src.core.providers.errors import (
    RateLimitError,
    InvalidRequestError,
    ContextLengthExceededError,
    ServiceUnavailableError,
)


@pytest.fixture
def config_path():
    """Path to test provider config."""
    return Path(__file__).parent.parent / "src" / "config" / "providers.yaml"


@pytest.fixture
def artifact_manager(tmp_path):
    """Create artifact manager for testing."""
    return ArtifactManager(tmp_path)

@pytest.fixture
def service_registry(config_path):
    """Initialize service registry with test config."""
    registry = ServiceRegistry()
    registry.load_config(config_path)
    return registry

@pytest.fixture
def context(artifact_manager):
    """Create test context."""
    return PipelineContext("test_task", artifact_manager)

# Test helper class - not a test class itself
class HelperPlugin(PluginBase):
    """Helper plugin implementation for testing."""
    async def run(self, context: PipelineContext) -> None:
        pass


def test_service_registry_initialization(service_registry):
    """Test service registry loads providers correctly."""
    # Get default chat provider (should be OpenAI)
    chat_provider = service_registry.get_chat_provider()
    assert isinstance(chat_provider, OpenAIChatProvider)
    
    # Get default transcription service (should be Whisper)
    transcription = service_registry.get_transcription()
    assert isinstance(transcription, WhisperTranscriptionService)


def test_provider_registration(service_registry):
    """Test provider registration and retrieval."""
    # Get specific providers
    openai = service_registry.get_chat_provider("openai")
    assert isinstance(openai, OpenAIChatProvider)
    
    ollama = service_registry.get_chat_provider("ollama")
    assert isinstance(ollama, OllamaChatProvider)
    
    whisper = service_registry.get_transcription("whisper")
    assert isinstance(whisper, WhisperTranscriptionService)


def test_supported_models():
    """Test provider supported models."""
    openai = OpenAIChatProvider()
    assert "gpt-4o" in openai.supported_models
    assert "gpt-3.5-turbo" in openai.supported_models
    
    ollama = OllamaChatProvider()
    assert "llama2" in ollama.supported_models
    assert "mistral" in ollama.supported_models


def test_supported_formats():
    """Test transcription service supported formats."""
    whisper = WhisperTranscriptionService()
    formats = whisper.supported_formats
    assert "mp3" in formats
    assert "wav" in formats
    assert "mp4" in formats


@pytest.mark.integration
@pytest.mark.asyncio
async def test_openai_chat():
    """Test OpenAI chat completion."""
    if not os.getenv("OPENAI_API_KEY"):
        pytest.skip("OpenAI API key not set")
        
    provider = OpenAIChatProvider({
        "api_key": os.getenv("OPENAI_API_KEY")
    })
    
    messages = [
        {"role": "user", "content": "Say hello!"}
    ]
    
    response = await provider.chat(messages)
    assert "content" in response
    assert "role" in response
    assert response["role"] == "assistant"
    assert len(response["content"]) > 0


    @pytest.mark.asyncio
    async def test_ollama_chat():
        """Test Ollama chat completion."""
        provider = OllamaChatProvider()
        
        messages = [
            {"role": "user", "content": "Say hello!"}
        ]
        
        try:
            response = await provider.chat(messages)
            assert "content" in response
            assert "role" in response
            assert response["role"] == "assistant"
            assert len(response["content"]) > 0
        except (ValueError, ServiceUnavailableError) as e:
            if "connection refused" in str(e).lower() or "not found" in str(e).lower():
                pytest.skip("Ollama server not running or model not available")
            raise


    @pytest.mark.asyncio
    async def test_whisper_transcription(tmp_path):
        """Test Whisper transcription."""
        # Create a valid WAV file header
        wav_header = (
            b'RIFF'  # ChunkID
            b'\x24\x00\x00\x00'  # ChunkSize (36 bytes)
            b'WAVE'  # Format
            b'fmt '  # Subchunk1ID
            b'\x10\x00\x00\x00'  # Subchunk1Size (16 bytes)
            b'\x01\x00'  # AudioFormat (1 = PCM)
            b'\x01\x00'  # NumChannels (1 = Mono)
            b'\x44\xAC\x00\x00'  # SampleRate (44100 Hz)
            b'\x88\x58\x01\x00'  # ByteRate
            b'\x02\x00'  # BlockAlign
            b'\x10\x00'  # BitsPerSample (16)
            b'data'  # Subchunk2ID
            b'\x00\x00\x00\x00'  # Subchunk2Size (0 bytes of audio data)
        )
        
        audio_file = tmp_path / "test.wav"
        audio_file.write_bytes(wav_header)
        
        service = WhisperTranscriptionService()
        
        try:
            result = await service.transcribe(str(audio_file))
            assert isinstance(result, dict)
            assert "text" in result
        except ServiceUnavailableError as e:
            if "model not found" in str(e).lower():
                pytest.skip("Whisper model not available")
            raise


def test_invalid_provider(service_registry):
    """Test error handling for invalid providers."""
    with pytest.raises(ValueError):
        service_registry.get_chat_provider("invalid")
    
    with pytest.raises(ValueError):
        service_registry.get_transcription("invalid")


def test_missing_default(config_path):
    """Test error handling for missing defaults."""
    # Create registry without loading config
    registry = ServiceRegistry()
    
    with pytest.raises(ValueError):
        registry.get_chat_provider()
    
    with pytest.raises(ValueError):
        registry.get_transcription()


@pytest.mark.asyncio
async def test_context_provider_integration(context, service_registry):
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


    @pytest.mark.asyncio
    async def test_plugin_provider_integration(context, service_registry):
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


    @pytest.mark.asyncio
    async def test_provider_model_validation(context, service_registry):
        """Test model validation in provider configuration."""
        provider = service_registry.get_chat_provider("openai")
        
        # Valid model
        context.set_provider(provider, "gpt-4")
        assert context.get_model() == "gpt-4"
        
        # Invalid model should still set but fail on use
        context.set_provider(provider, "invalid-model")
        try:
            await provider.chat(
                [{"role": "user", "content": "Test"}],
                model=context.get_model()
            )
            pytest.fail("Expected error for invalid model")
        except (AuthenticationError, InvalidRequestError) as e:
            if "api key" in str(e).lower():
                pytest.skip("OpenAI API key not configured")
            # Other errors should propagate
            raise
