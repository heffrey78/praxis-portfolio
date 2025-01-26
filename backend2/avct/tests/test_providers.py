"""Tests for AI service providers."""

import os
import pytest
from pathlib import Path

from avct.core.providers import (
    ServiceRegistry,
    ChatProvider,
    TranscriptionService,
    EmbeddingService,
    OpenAIChatProvider,
    WhisperTranscriptionService,
    OllamaChatProvider
)


@pytest.fixture
def config_path():
    """Path to test provider config."""
    return Path(__file__).parent.parent / "config" / "providers.yaml"


@pytest.fixture
def service_registry(config_path):
    """Initialize service registry with test config."""
    registry = ServiceRegistry()
    registry.load_config(config_path)
    return registry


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
    assert "gpt-4" in openai.supported_models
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
    except ValueError as e:
        if "connection refused" in str(e).lower():
            pytest.skip("Ollama server not running")
        raise


@pytest.mark.asyncio
async def test_whisper_transcription(tmp_path):
    """Test Whisper transcription."""
    # Create a small test audio file
    audio_file = tmp_path / "test.wav"
    audio_file.write_bytes(b"")  # Empty file for testing
    
    service = WhisperTranscriptionService()
    
    with pytest.raises(ValueError):
        # Should fail with empty/invalid audio file
        await service.transcribe(str(audio_file))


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
