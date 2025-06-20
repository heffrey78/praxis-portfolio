# TASK-20250120-07 - Add Configuration Validation to Providers
Status: BACKLOG
Priority: LOW
Assignee: TBD
Created: 2025-01-20
Updated: 2025-01-20

## User Story
As a developer configuring AI providers
I want provider configurations to be validated with clear error messages
So that misconfigurations are caught early rather than causing runtime failures

## Current Problem Understanding

Provider classes have configuration issues:
1. **No validation**: Configs accepted as raw dicts without validation
2. **Copy-paste pattern**: `self.config = config or {}` repeated everywhere
3. **Silent failures**: Invalid config keys are silently ignored
4. **Runtime errors**: Bad configs only discovered when provider is used
5. **No schema documentation**: Unclear what config options are valid

### Key Affected Files
- `src/core/providers/base.py` - Base classes lacking validation
- `src/core/providers/openai.py` - Accepts any config
- `src/core/providers/anthropic.py` - No config validation
- `src/core/providers/ollama.py` - Missing schema
- All provider implementations

## Acceptance Criteria
- [ ] Each provider has a Pydantic config model
- [ ] Configs are validated on provider instantiation
- [ ] Clear error messages for invalid configs
- [ ] Config schemas are self-documenting
- [ ] Backward compatibility maintained
- [ ] Common config patterns extracted to base
- [ ] Type hints for all config options

## Gherkin Scenarios

```gherkin
Feature: Provider Configuration Validation

Scenario: Invalid config rejected early
  Given I create an OpenAI provider
  When I pass invalid configuration {"invalid_key": "value"}
  Then a ValidationError should be raised
  And the error message should list valid options
  And the provider should not be created

Scenario: Valid config with defaults
  Given I create an Anthropic provider
  When I pass partial valid config {"api_key": "sk-..."}
  Then the provider should be created successfully
  And default values should be applied for missing options
  And the merged config should be type-safe

Scenario: Environment variable expansion
  Given I have environment variable OPENAI_API_KEY set
  When I create provider with config {"api_key": "${OPENAI_API_KEY}"}
  Then the environment variable should be resolved
  And the actual API key should be used
  And validation should occur after expansion

Scenario: Config inheritance
  Given I create a custom provider extending BaseProvider
  When I define additional config fields
  Then base config fields should be inherited
  And validation should cover all fields
  And type hints should be accurate
```

## Testing & Validation Steps

### Unit Tests Required
- Test each provider's config validation
- Test invalid config rejection
- Test default value application
- Test environment variable expansion
- Test config inheritance

### Integration Tests Required
- Test provider creation with various configs
- Test runtime behavior with validated configs
- Test backward compatibility

### Manual Testing Checklist
- [ ] Try creating providers with bad configs
- [ ] Verify error messages are helpful
- [ ] Check IDE autocomplete for configs
- [ ] Test with existing config files
- [ ] Verify no breaking changes

### Performance Criteria
- Config validation < 1ms
- No impact on provider operation
- Minimal memory overhead

## Behavioral Contract

### Config Models
```python
from pydantic import BaseModel, Field

class BaseProviderConfig(BaseModel):
    """Base configuration for all providers."""
    timeout: int = Field(default=30, description="Request timeout in seconds")
    max_retries: int = Field(default=3, description="Maximum retry attempts")
    
    class Config:
        extra = "forbid"  # Reject unknown fields

class OpenAIProviderConfig(BaseProviderConfig):
    """OpenAI-specific configuration."""
    api_key: str = Field(description="OpenAI API key")
    base_url: Optional[str] = Field(default=None, description="Custom API endpoint")
    model: str = Field(default="gpt-4", description="Default model")
    temperature: float = Field(default=0.7, ge=0, le=2)
```

### Provider Implementation
```python
class OpenAIProvider(BaseProvider):
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        # Validate and convert to model
        config_dict = config or {}
        self.config = OpenAIProviderConfig(**config_dict)
        super().__init__()
```

### Configurable Mixin
```python
class ConfigurableMixin(Generic[T]):
    """Mixin for configuration handling."""
    config_class: Type[T]
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        config_dict = self._expand_env_vars(config or {})
        self.config = self.config_class(**config_dict)
```

## Implementation Plan

### Step 1: Create base config models
```python
# src/core/providers/configs.py
from pydantic import BaseModel

class BaseProviderConfig(BaseModel):
    # Common fields
    pass
```

### Step 2: Create ConfigurableMixin
```python
# src/core/providers/base.py
class ConfigurableMixin:
    # Implementation as above
    pass
```

### Step 3: Define provider-specific configs
1. OpenAIProviderConfig
2. AnthropicProviderConfig  
3. OllamaProviderConfig
4. Others as needed

### Step 4: Update base provider classes
1. Add ConfigurableMixin to inheritance
2. Remove repeated config pattern
3. Add config type annotations

### Step 5: Update each provider
1. Specify config_class attribute
2. Update __init__ to use mixin
3. Access config via self.config.field

### Step 6: Add environment expansion
```python
def _expand_env_vars(self, config: Dict) -> Dict:
    """Expand ${VAR} patterns in config values."""
    # Implementation
```

### Step 7: Update documentation
1. Generate config docs from models
2. Add examples to README
3. Update provider docs

## Parent/Sub Tasks
- Parent Task: Code smell remediation initiative
- Related: Provider system improvements

## Cross-Task Validation
- Interfaces: Config becomes typed model
- Integration: ServiceRegistry needs updates
- Breaking changes: Raw dict access changes
- Migration: Provide compatibility layer

## Code References
- `src/core/providers/base.py:14,70` - Repeated pattern
- All provider `__init__` methods
- ServiceRegistry provider loading

## Migration Examples

### Before (No validation)
```python
class OpenAIProvider(BaseProvider):
    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        # Hope config["api_key"] exists!
        self.client = OpenAI(api_key=self.config["api_key"])
```

### After (With validation)
```python
class OpenAIProvider(BaseProvider, ConfigurableMixin):
    config_class = OpenAIProviderConfig
    
    def __init__(self, config: Optional[Dict] = None):
        super().__init__(config)
        # self.config is now typed and validated!
        self.client = OpenAI(api_key=self.config.api_key)
```

### Config File Example
```yaml
providers:
  openai:
    api_key: ${OPENAI_API_KEY}
    model: gpt-4
    temperature: 0.7
    max_retries: 5  # Validated!
    invalid_key: test  # Rejected with clear error!
```

## Benefits
- Early error detection
- Self-documenting configs
- IDE autocomplete support
- Consistent validation
- Better user experience