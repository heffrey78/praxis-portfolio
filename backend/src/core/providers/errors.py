"""Custom error classes for AI service providers."""

class ProviderError(Exception):
    """Base class for provider-related errors."""
    def __init__(self, message: str, provider: str = None):
        self.provider = provider
        super().__init__(message)


class ConfigurationError(ProviderError):
    """Raised when there's an issue with provider configuration."""
    pass


class AuthenticationError(ProviderError):
    """Raised when authentication with a provider fails."""
    pass


class RateLimitError(ProviderError):
    """Raised when provider rate limits are exceeded."""
    def __init__(self, message: str, provider: str = None, retry_after: int = None):
        self.retry_after = retry_after
        super().__init__(message, provider)


class ModelNotFoundError(ProviderError):
    """Raised when requested model is not available."""
    def __init__(self, message: str, provider: str = None, model: str = None):
        self.model = model
        super().__init__(message, provider)


class InvalidRequestError(ProviderError):
    """Raised when the request to the provider is invalid."""
    pass


class ServiceUnavailableError(ProviderError):
    """Raised when the provider service is unavailable."""
    pass


class QuotaExceededError(ProviderError):
    """Raised when provider quota is exceeded."""
    pass


class ContentFilterError(ProviderError):
    """Raised when content is filtered by provider's safety system."""
    pass


class ContextLengthExceededError(ProviderError):
    """Raised when input exceeds provider's context length limits."""
    def __init__(self, message: str, provider: str = None, max_tokens: int = None):
        self.max_tokens = max_tokens
        super().__init__(message, provider)
