"""Custom error classes for AI service providers."""

from typing import Optional


class ProviderError(Exception):
    """Base class for provider-related errors."""

    def __init__(self, message: str, provider: Optional[str] = None) -> None:
        self.provider = provider
        super().__init__(message)


class ConfigurationError(ProviderError):
    """Raised when there's an issue with provider configuration."""


class AuthenticationError(ProviderError):
    """Raised when authentication with a provider fails."""


class RateLimitError(ProviderError):
    """Raised when provider rate limits are exceeded."""

    def __init__(
        self,
        message: str,
        provider: Optional[str] = None,
        retry_after: Optional[int] = None,
    ) -> None:
        self.retry_after = retry_after
        super().__init__(message, provider)


class ModelNotFoundError(ProviderError):
    """Raised when requested model is not available."""

    def __init__(
        self, message: str, provider: Optional[str] = None, model: Optional[str] = None
    ) -> None:
        self.model = model
        super().__init__(message, provider)


class InvalidRequestError(ProviderError):
    """Raised when the request to the provider is invalid."""


class ServiceUnavailableError(ProviderError):
    """Raised when the provider service is unavailable."""


class QuotaExceededError(ProviderError):
    """Raised when provider quota is exceeded."""


class ContentFilterError(ProviderError):
    """Raised when content is filtered by provider's safety system."""


class ContextLengthExceededError(ProviderError):
    """Raised when input exceeds provider's context length limits."""

    def __init__(
        self,
        message: str,
        provider: Optional[str] = None,
        max_tokens: Optional[int] = None,
    ) -> None:
        self.max_tokens = max_tokens
        super().__init__(message, provider)
