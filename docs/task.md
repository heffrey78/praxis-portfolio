Below is a description of a task that needs to be completed.

---

# AVCT Multi-Provider AI Support Implementation Plan

## Overview of Current Implementation
The current plan provides a good foundation for multi-provider support but can be enhanced in several areas. Let's break down the improvements and additional considerations needed.

## Key Improvements Needed

### 1. Enhanced AI Provider Architecture

```python
class ChatProvider(ABC):
    """Abstract base class for chat/completion providers."""
    @abstractmethod
    async def chat(self, messages: List[Dict], **params) -> Dict:
        """Chat completion endpoint."""
        pass

    @property
    @abstractmethod
    def supported_models(self) -> List[str]:
        """List of supported model identifiers."""
        pass

class TranscriptionService(ABC):
    """Abstract base class for transcription services (e.g., Whisper)."""
    @abstractmethod
    async def transcribe(self, audio_file: str, **params) -> Dict:
        """Audio transcription endpoint."""
        pass

    @property
    @abstractmethod
    def supported_formats(self) -> List[str]:
        """List of supported audio formats."""
        pass

class EmbeddingService(ABC):
    """Abstract base class for embedding services."""
    @abstractmethod
    async def embed(self, text: str, **params) -> List[float]:
        """Text embedding endpoint."""
        pass

    @property
    @abstractmethod
    def dimensions(self) -> int:
        """Dimensionality of the embeddings."""
        pass

# Concrete implementations
class OpenAIChatProvider(ChatProvider):
    """OpenAI's chat completion provider."""
    async def chat(self, messages: List[Dict], **params) -> Dict:
        # Implementation for OpenAI chat
        pass

class WhisperTranscriptionService(TranscriptionService):
    """Whisper-based transcription service."""
    async def transcribe(self, audio_file: str, **params) -> Dict:
        # Implementation for Whisper transcription
        pass

class OllamaChatProvider(ChatProvider):
    """Ollama's local chat completion provider."""
    async def chat(self, messages: List[Dict], **params) -> Dict:
        # Implementation for Ollama chat
        pass
```

### 2. Configuration Management

#### Provider Configuration
```yaml
providers:
  openai:
    name: OpenAI
    api_key: ${OPENAI_API_KEY}
    base_url: https://api.openai.com/v1
    default_model: gpt-4
    models:
      - id: gpt-4
        name: GPT-4
        capabilities: ["chat", "function_calling"]
      - id: gpt-3.5-turbo
        name: GPT-3.5 Turbo
        capabilities: ["chat"]
      - id: whisper-1
        name: Whisper v1
        capabilities: ["transcription"]
        
  anthropic:
    name: Anthropic
    api_key: ${ANTHROPIC_API_KEY}
    models:
      - id: claude-3-opus-20240229
        name: Claude 3 Opus
        capabilities: ["chat", "function_calling"]
      - id: claude-3-sonnet-20240229
        name: Claude 3 Sonnet
        capabilities: ["chat"]

  ollama:
    name: Ollama
    base_url: http://localhost:11434
    models:
      - id: llama2
        name: Llama 2
        capabilities: ["chat"]
```

### 3. Provider Manager Implementation

```python
class ServiceRegistry:
    """Registry for AI service providers."""
    def __init__(self):
        self._chat_providers: Dict[str, ChatProvider] = {}
        self._transcription_services: Dict[str, TranscriptionService] = {}
        self._embedding_services: Dict[str, EmbeddingService] = {}
        self._configs: Dict[str, Dict] = {}
        self._default_chat_provider = None
        self._default_transcription = None
        self._default_embedding = None
        
    def load_config(self, config_path: str = "config/providers.yaml"):
        """Load provider configurations."""
        with open(config_path) as f:
            config = yaml.safe_load(f)
            self._process_config(config)
    
    def _process_config(self, config: Dict):
        """Process and validate provider configurations."""
        for provider_id, provider_config in config["providers"].items():
            if "chat" in provider_config.get("capabilities", []):
                self.register_chat_provider(provider_id, provider_config)
            if "transcription" in provider_config.get("capabilities", []):
                self.register_transcription(provider_id, provider_config)
            if "embedding" in provider_config.get("capabilities", []):
                self.register_embedding(provider_id, provider_config)
    
    def register_chat_provider(self, provider_id: str, config: Dict):
        """Register a chat completion provider."""
        provider_class = self._get_chat_provider_class(provider_id)
        self._chat_providers[provider_id] = provider_class(config)
        self._configs[provider_id] = config
    
    def register_transcription(self, provider_id: str, config: Dict):
        """Register a transcription service."""
        service_class = self._get_transcription_class(provider_id)
        self._transcription_services[provider_id] = service_class(config)
    
    def get_chat_provider(self, provider_id: Optional[str] = None) -> ChatProvider:
        """Get chat provider instance by ID or default."""
        if provider_id is None:
            if self._default_chat_provider is None:
                raise ValueError("No default chat provider configured")
            return self._default_chat_provider
        if provider_id not in self._chat_providers:
            raise ValueError(f"Chat provider '{provider_id}' not found")
        return self._chat_providers[provider_id]
    
    def get_transcription(self, service_id: Optional[str] = None) -> TranscriptionService:
        """Get transcription service by ID or default."""
        if service_id is None:
            if self._default_transcription is None:
                raise ValueError("No default transcription service configured")
            return self._default_transcription
        if service_id not in self._transcription_services:
            raise ValueError(f"Transcription service '{service_id}' not found")
        return self._transcription_services[service_id]
```
```

### 4. CLI Integration

#### Updated Pipeline Parameters
```python
@app.command(name="run")
def run_pipeline(
    provider: str = typer.Option(None, "--provider", "-p", help="AI provider to use"),
    model: str = typer.Option(None, "--model", "-m", help="Model to use"),
    temperature: float = typer.Option(0.7, "--temperature", "-t", help="Model temperature"),
    max_tokens: int = typer.Option(None, "--max-tokens", help="Maximum tokens to generate"),
    api_key: str = typer.Option(None, "--api-key", help="Provider API key"),
    base_url: str = typer.Option(None, "--base-url", help="Provider base URL"),
):
    """Run pipeline with specified AI provider configuration."""
```

### 5. Plugin System Updates

#### Base Plugin Modifications
```python
class PluginBase(ABC):
    def __init__(
        self,
        provider_manager: AIProviderManager,
        artifact_manager: ArtifactManager,
        config: Optional[Dict] = None
    ):
        self.provider_manager = provider_manager
        self.artifact_manager = artifact_manager
        self.config = config or {}
        
    def get_provider(self, provider_id: Optional[str] = None) -> AIProvider:
        """Get AI provider instance."""
        return self.provider_manager.get_provider(provider_id)
```

## Implementation Steps

1. **Provider Interface & Classes**
   - Create abstract `AIProvider` base class
   - Implement provider-specific classes (OpenAI, Anthropic, Ollama)
   - Add robust error handling and rate limiting

2. **Configuration System**
   - Add provider configuration schema
   - Implement environment variable interpolation
   - Add validation for provider configurations
   - Support runtime configuration updates

3. **Provider Manager**
   - Implement provider registration system
   - Add provider capability checking
   - Add model validation and selection
   - Implement provider fallback logic

4. **CLI Integration**
   - Add provider selection options
   - Implement model selection
   - Add parameter overrides
   - Update help documentation

5. **Plugin Updates**
   - Update plugin base class
   - Modify existing plugins to use provider manager
   - Add provider capability checks
   - Update plugin tests

6. **Testing & Validation**
   - Add provider mock implementations
   - Create provider test suite
   - Update existing tests
   - Add integration tests

## Key Features & Improvements

### 1. Enhanced Provider Management
- Dynamic provider registration
- Capability-based provider selection
- Robust error handling and retries
- Rate limiting and quota management

### 2. Improved Configuration
- Environment variable support
- Runtime configuration updates
- Provider-specific defaults
- Model capability validation

### 3. Better Error Handling
- Provider-specific error mapping
- Automatic retries with backoff
- Detailed error reporting
- Fallback provider support

### 4. Enhanced CLI Experience
- Interactive provider selection
- Model suggestions based on task
- Parameter validation
- Improved help documentation

### 5. Better Testing Support
- Mock provider implementations
- Comprehensive test suite
- Integration test helpers
- Configuration validation

## Migration Plan

1. **Phase 1: Core Infrastructure**
   - Implement provider base classes
   - Add configuration system
   - Create provider manager

2. **Phase 2: Plugin Updates**
   - Update plugin base class
   - Modify existing plugins
   - Update tests

3. **Phase 3: CLI Integration**
   - Add provider options
   - Update documentation
   - Add validation

4. **Phase 4: Testing & Validation**
   - Add provider tests
   - Update integration tests
   - Add migration guides

---


## Completed Changes:

1. Enhanced Error Handling
- Created custom error hierarchy for provider-specific errors
- Implemented proper error mapping for each provider
- Added detailed error messages and provider context

2. Rate Limiting
- Implemented token bucket algorithm for rate limiting
- Added configurable rate limits per provider
- Added burst capacity handling
- Implemented async-safe rate limiting

3. Retry Mechanism
- Added retry decorator with exponential backoff
- Implemented configurable retry settings
- Added jitter to prevent thundering herd
- Added retry-after support for rate limits

4. Provider Improvements
- Updated OpenAI provider with error handling and rate limiting
- Enhanced Ollama provider with proper error mapping
- Added resource management to Whisper provider
- Improved configuration handling

5. Configuration System
- Created comprehensive provider configuration schema
- Added support for per-provider rate limits
- Added model capability definitions
- Implemented provider defaults

## Additional Improvements:

1. Testing
- Add unit tests for error handling
- Add integration tests for rate limiting
- Create mock providers for testing
- Add configuration validation tests

2. Monitoring
- Add telemetry for rate limit hits
- Track retry statistics
- Monitor provider availability
- Log error patterns

3. Documentation
- Add API documentation
- Create configuration guide
- Document error handling patterns
- Add usage examples

## Learnings and Notes:

1. Error Handling
- Custom error hierarchy improves error handling clarity
- Provider-specific error mapping aids debugging
- Consistent error patterns across providers

2. Rate Limiting
- Token bucket algorithm works well for API rate limiting
- Burst capacity important for handling spikes
- Per-provider limits allow fine-grained control

3. Configuration
- YAML format provides good readability
- Environment variable interpolation adds flexibility
- Model capabilities help with feature discovery

4. Architecture
- Abstract base classes provide good foundation
- Service registry pattern works well
- Async support critical for performance
