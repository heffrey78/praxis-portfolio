"""Base classes for AI service providers."""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any, AsyncGenerator
import yaml
from pathlib import Path
import threading


class ChatProvider(ABC):
    """Abstract base class for chat/completion providers."""
    
    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
    
    @abstractmethod
    async def chat(self, messages: List[Dict], **params) -> Dict:
        """Chat completion endpoint.
        
        Args:
            messages: List of message dictionaries with 'role' and 'content'
            **params: Additional provider-specific parameters
            
        Returns:
            Dict containing the chat completion response
        """
        pass

    @abstractmethod
    async def stream_chat(self, messages: List[Dict], **params) -> AsyncGenerator[str, None]:
        """Streaming chat completion endpoint.
        
        Args:
            messages: List of message dictionaries with 'role' and 'content'
            **params: Additional provider-specific parameters
            
        Yields:
            str: Chunks of the chat completion response
        """
        # This is an abstract method, implementations should override this.
        # The type hint for an async generator requires yielding something,
        # even if the abstract method itself doesn't.
        if False: # pragma: no cover
            yield ""

    @property
    @abstractmethod
    def supported_models(self) -> List[str]:
        """List of supported model identifiers."""
        pass
    
    async def get_available_models(self) -> List[str]:
        """Get dynamically available models from the provider.
        
        Default implementation returns the static supported_models list.
        Providers can override this to query their API for available models.
        
        Returns:
            List of available model IDs
        """
        return self.supported_models


class TranscriptionService(ABC):
    """Abstract base class for transcription services."""
    
    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
    
    @abstractmethod
    async def transcribe(self, audio_file: str, **params) -> Dict:
        """Audio transcription endpoint.
        
        Args:
            audio_file: Path to the audio file
            **params: Additional provider-specific parameters
            
        Returns:
            Dict containing the transcription response
        """
        pass

    @property
    @abstractmethod
    def supported_formats(self) -> List[str]:
        """List of supported audio formats."""
        pass


class EmbeddingService(ABC):
    """Abstract base class for embedding services."""
    
    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
    
    @abstractmethod
    async def embed(self, text: str, **params) -> List[float]:
        """Text embedding endpoint.
        
        Args:
            text: Input text to embed
            **params: Additional provider-specific parameters
            
        Returns:
            List of embedding values
        """
        pass

    @property
    @abstractmethod
    def dimensions(self) -> int:
        """Dimensionality of the embeddings."""
        pass


class ServiceRegistry:
    """Registry for AI service providers."""
    
    def __init__(self):
        # Store provider configurations instead of instances
        self._provider_configs: Dict[str, Dict] = {}
        self._default_provider_ids: Dict[str, str] = {}
        
        # Cache for instantiated providers (lazy loading)
        self._chat_providers: Dict[str, ChatProvider] = {}
        self._transcription_services: Dict[str, TranscriptionService] = {}
        self._embedding_services: Dict[str, EmbeddingService] = {}
        
        # Thread safety for lazy loading
        self._lock = threading.RLock()

    def load_config(self, config_path: Path = Path("config/providers.yaml")):
        """Load provider configurations.
        
        Args:
            config_path: Path to the YAML configuration file
        """
        # Ensure config_path is a Path object
        if not isinstance(config_path, Path):
            config_path = Path(config_path)
            
        if not config_path.exists():
            return  # Gracefully handle missing config
            
        with open(config_path) as f:
            config = yaml.safe_load(f)
            self._process_config(config)

    def _interpolate_env_vars(self, value: str) -> str:
        """Interpolate environment variables in string values.
        
        Args:
            value: String value that may contain ${VAR} references
            
        Returns:
            String with environment variables interpolated
        """
        import re
        import os
        
        def replace_env_var(match):
            var_name = match.group(1)
            return os.getenv(var_name, "")
            
        return re.sub(r'\${([^}]+)}', replace_env_var, value)

    def _process_config(self, config: Dict):
        """Process and validate provider configurations.
        
        Args:
            config: Provider configuration dictionary
        """
        # Store provider configurations (don't instantiate yet)
        for provider_id, provider_config in config.get("providers", {}).items():
            # Interpolate environment variables in api_key
            if "api_key" in provider_config:
                provider_config["api_key"] = self._interpolate_env_vars(provider_config["api_key"])
            
            # Store configuration for lazy loading
            self._provider_configs[provider_id] = provider_config
            
            # Register provider capabilities based on provider type and config
            try:
                self._register_provider_capabilities(provider_id, provider_config)
            except Exception as e:
                # Log configuration loading failures but don't crash
                import logging
                logger = logging.getLogger(__name__)
                logger.warning(f"Failed to register capabilities for provider '{provider_id}': {str(e)}")

        # Store default provider IDs (don't resolve to instances yet)
        defaults = config.get("defaults", {})
        if "chat" in defaults:
            self._default_provider_ids["chat"] = defaults["chat"]
        if "transcription" in defaults:
            self._default_provider_ids["transcription"] = defaults["transcription"]
        if "embedding" in defaults:
            self._default_provider_ids["embedding"] = defaults["embedding"]

    def _register_provider_capabilities(self, provider_id: str, provider_config: Dict):
        """Register provider for its supported capabilities.
        
        Args:
            provider_id: Provider identifier
            provider_config: Provider configuration
        """
        # Register based on provider type and explicit capabilities
        if provider_id == "openai":
            # OpenAI supports chat by default
            self.register_chat_provider(provider_id, provider_config)
            
            # Check if embedding capability is explicitly configured
            capabilities = provider_config.get("capabilities", [])
            models = provider_config.get("models", [])
            
            # Register embedding if explicitly listed in capabilities or if embedding models are present
            has_embedding_capability = "embedding" in capabilities
            has_embedding_models = any(
                "embedding" in model.get("capabilities", []) 
                for model in models
            )
            
            if has_embedding_capability or has_embedding_models:
                self.register_embedding(provider_id, provider_config)
                
        elif provider_id == "anthropic":
            self.register_chat_provider(provider_id, provider_config)
            
        elif provider_id == "ollama":
            self.register_chat_provider(provider_id, provider_config)
            
        elif provider_id == "whisper":
            self.register_transcription(provider_id, provider_config)
            
        else:
            # For unknown providers, try to infer capabilities from config
            capabilities = provider_config.get("capabilities", [])
            if "chat" in capabilities:
                self.register_chat_provider(provider_id, provider_config)
            if "transcription" in capabilities:
                self.register_transcription(provider_id, provider_config)
            if "embedding" in capabilities:
                self.register_embedding(provider_id, provider_config)

    def _get_or_create_chat_provider(self, provider_id: str) -> ChatProvider:
        """Get or create a chat provider instance (lazy loading).
        
        Args:
            provider_id: Provider identifier
            
        Returns:
            ChatProvider instance
            
        Raises:
            ValueError: If provider not configured or failed to initialize
        """
        # Return cached instance if available (thread-safe check)
        with self._lock:
            if provider_id in self._chat_providers:
                return self._chat_providers[provider_id]
        
            # Check if provider is configured
            if provider_id not in self._provider_configs:
                raise ValueError(f"Chat provider '{provider_id}' not configured")
            
            # Get configuration
            config = self._provider_configs[provider_id]
            
            # Instantiate provider
            try:
                provider_class = self._get_provider_class(provider_id, "chat")
                provider_instance = provider_class(config)
                
                # Cache the instance
                self._chat_providers[provider_id] = provider_instance
                return provider_instance
                
            except Exception as e:
                raise ValueError(f"Failed to initialize chat provider '{provider_id}': {str(e)}") from e

    def _get_or_create_transcription_service(self, service_id: str) -> TranscriptionService:
        """Get or create a transcription service instance (lazy loading)."""
        with self._lock:
            if service_id in self._transcription_services:
                return self._transcription_services[service_id]
            
            if service_id not in self._provider_configs:
                raise ValueError(f"Transcription service '{service_id}' not configured")
            
            config = self._provider_configs[service_id]
            
            try:
                service_class = self._get_provider_class(service_id, "transcription")
                service_instance = service_class(config)
                
                self._transcription_services[service_id] = service_instance
                return service_instance
                
            except Exception as e:
                raise ValueError(f"Failed to initialize transcription service '{service_id}': {str(e)}") from e

    def _get_or_create_embedding_service(self, service_id: str) -> EmbeddingService:
        """Get or create an embedding service instance (lazy loading)."""
        with self._lock:
            if service_id in self._embedding_services:
                return self._embedding_services[service_id]
            
            if service_id not in self._provider_configs:
                raise ValueError(f"Embedding service '{service_id}' not configured")
            
            config = self._provider_configs[service_id]
            
            try:
                service_class = self._get_provider_class(service_id, "embedding")
                service_instance = service_class(config)
                
                self._embedding_services[service_id] = service_instance
                return service_instance
                
            except Exception as e:
                raise ValueError(f"Failed to initialize embedding service '{service_id}': {str(e)}") from e

    def register_chat_provider(self, provider_id: str, config: Dict):
        """Register a chat completion provider configuration.
        
        Args:
            provider_id: Unique identifier for the provider
            config: Provider configuration
        """
        self._provider_configs[provider_id] = config

    def register_transcription(self, provider_id: str, config: Dict):
        """Register a transcription service configuration.
        
        Args:
            provider_id: Unique identifier for the service
            config: Service configuration
        """
        self._provider_configs[provider_id] = config

    def register_embedding(self, provider_id: str, config: Dict):
        """Register an embedding service configuration.
        
        Args:
            provider_id: Unique identifier for the service
            config: Service configuration
        """
        self._provider_configs[provider_id] = config

    def _get_provider_class(self, provider_id: str, capability: str) -> Any:
        """Get the appropriate provider class based on ID and capability.
        
        Args:
            provider_id: Provider identifier
            capability: Required capability ("chat", "transcription", or "embedding")
            
        Returns:
            Provider class
            
        Raises:
            ValueError: If provider or capability not supported
        """
        provider_map = {
            "openai": {
                "chat": "OpenAIChatProvider",
                "embedding": "OpenAIEmbeddingService"
            },
            "anthropic": {
                "chat": "AnthropicChatProvider"
            },
            "ollama": {
                "chat": "OllamaChatProvider"
            },
            "whisper": {
                "transcription": "WhisperTranscriptionService"
            }
        }
        
        if provider_id not in provider_map:
            raise ValueError(f"Unsupported provider: {provider_id}")
            
        if capability not in provider_map[provider_id]:
            raise ValueError(f"Provider {provider_id} does not support {capability}")
            
        # Import the appropriate class
        class_name = provider_map[provider_id][capability]
        module = __import__(f"src.core.providers.{provider_id}", fromlist=[class_name])
        return getattr(module, class_name)

    def get_chat_provider(self, provider_id: Optional[str] = None) -> ChatProvider:
        """Get chat provider instance by ID or default.
        
        Args:
            provider_id: Optional provider ID
            
        Returns:
            ChatProvider instance
            
        Raises:
            ValueError: If provider not found or no default set
        """
        if provider_id is None:
            # Use default provider
            if "chat" not in self._default_provider_ids:
                raise ValueError("No default chat provider configured")
            provider_id = self._default_provider_ids["chat"]
            
        return self._get_or_create_chat_provider(provider_id)

    def get_transcription(self, service_id: Optional[str] = None) -> TranscriptionService:
        """Get transcription service by ID or default.
        
        Args:
            service_id: Optional service ID
            
        Returns:
            TranscriptionService instance
            
        Raises:
            ValueError: If service not found or no default set
        """
        if service_id is None:
            if "transcription" not in self._default_provider_ids:
                raise ValueError("No default transcription service configured")
            service_id = self._default_provider_ids["transcription"]
            
        return self._get_or_create_transcription_service(service_id)

    def get_embedding(self, service_id: Optional[str] = None) -> EmbeddingService:
        """Get embedding service by ID or default.
        
        Args:
            service_id: Optional service ID
            
        Returns:
            EmbeddingService instance
            
        Raises:
            ValueError: If service not found or no default set
        """
        if service_id is None:
            if "embedding" not in self._default_provider_ids:
                raise ValueError("No default embedding service configured")
            service_id = self._default_provider_ids["embedding"]
            
        return self._get_or_create_embedding_service(service_id)
