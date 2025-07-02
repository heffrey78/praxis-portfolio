# TASK-20250126-03 - Improve Content-Summarize Plugin Error Logging

Status: BACKLOG
Priority: MEDIUM
Assignee: Unassigned
Created: 2025-01-26
Updated: 2025-01-26

## User Story

As a developer running tests
I want content-summarize plugin to gracefully handle missing providers without error logs
So that offline tests don't generate misleading error messages

## Background

The content-summarize plugin currently handles missing AI providers by catching exceptions and returning mock data. While this behavior is correct for offline testing, it logs the exception at ERROR level with a full stack trace. This creates noise in test logs and makes it appear that something is broken when it's actually working as designed.

The plugin should:
1. Detect missing provider configuration gracefully
2. Use mock mode without logging errors for expected cases
3. Only log actual errors when something unexpected happens
4. Potentially expose a mock_mode configuration flag

## Acceptance Criteria

- No ERROR logs when provider is intentionally not configured
- Mock data returned cleanly in offline/test scenarios  
- Actual provider errors still logged appropriately
- Optional mock_mode config flag to explicitly enable mock behavior
- INFO or DEBUG level logging for mock mode activation
- Existing functionality preserved

## Gherkin Scenarios

```gherkin
Feature: Graceful Provider Handling in Content-Summarize

Scenario: Missing provider triggers mock mode quietly
  Given no AI provider is configured
  When content-summarize plugin executes
  Then it should return mock summary data
  And log at INFO level "Using mock mode - no provider configured"
  And NOT log any ERROR messages

Scenario: Explicit mock mode configuration
  Given mock_mode is set to true in config
  When content-summarize plugin executes  
  Then it should return mock summary data
  And not attempt to call any provider
  And log at INFO level "Mock mode enabled by configuration"

Scenario: Real provider errors are still logged
  Given a provider is configured but returns an error
  When content-summarize plugin executes
  Then it should log the error at ERROR level
  And include appropriate error context

Scenario: Provider exists but specific model fails
  Given a provider is configured
  But the requested model is not available
  When content-summarize plugin executes
  Then it should log at WARNING level
  And fall back gracefully
```

## Testing & Validation Steps

### Unit Tests
1. Test mock mode with no provider - verify no ERROR logs
2. Test explicit mock_mode config flag
3. Test real provider errors are logged
4. Test graceful fallback behavior
5. Test log levels for different scenarios

### Integration Tests
1. Test offline pipeline execution - no error logs
2. Test with real provider - normal operation
3. Test provider failure scenarios
4. Test configuration precedence

### Manual Testing Checklist
- [ ] Run tests with no provider configured
- [ ] Verify clean test output (no ERROR spam)
- [ ] Test with mock_mode: true config
- [ ] Test with real provider
- [ ] Verify appropriate log levels

## Behavioral Contract

### Inputs
- `text`: String content to summarize
- `config.mock_mode`: Optional boolean flag
- `context.provider`: Optional AI provider

### Outputs  
- Summary data (real or mock)
- Appropriate log messages
- No exceptions thrown

### State Transitions
- No provider → Mock mode (INFO log)
- mock_mode=true → Mock mode (INFO log)  
- Provider error → Error logged, graceful handling
- Success → Normal operation

### Integration Points
- PluginBase.chat() method
- Context provider access
- Logging framework
- Config validation

## Implementation Guide

### Current Problematic Code

```python
# In process_content and helper functions
try:
    response = await plugin.chat(context, messages=[...])
    # process response
except Exception as e:
    logging.error(f"Failed to generate summary: {e}")  # Too aggressive!
    return ""
```

### Target Implementation

```python
# In ContentSummarizePlugin.run()
async def run(self, context: PipelineContext) -> ContentSummarizeOutput:
    """Run the content summarization plugin."""
    self.validate_requirements(context)
    
    # Check for explicit mock mode first
    mock_mode = self.get_config("mock_mode", False)
    
    if mock_mode:
        logger.info("Content-summarize: Mock mode enabled by configuration")
        result = await create_mock_summary(config)
    else:
        # Check if provider is available
        if not self._is_provider_available(context):
            logger.info("Content-summarize: No AI provider configured, using mock mode")
            result = await create_mock_summary(config)
        else:
            # Normal processing with real provider
            try:
                result = await process_content(context, config, self)
            except ProviderNotConfiguredError:
                # Expected case - handle gracefully
                logger.info("Content-summarize: Provider not available, falling back to mock mode")
                result = await create_mock_summary(config)
            except Exception as e:
                # Unexpected error - log it
                logger.error(f"Content-summarize: Unexpected error during processing: {e}", exc_info=True)
                raise

def _is_provider_available(self, context: PipelineContext) -> bool:
    """Check if an AI provider is configured and available."""
    try:
        provider = context.get_provider()
        return provider is not None
    except AttributeError:
        # Context doesn't support providers
        return False
```

```python
# Create custom exception for expected cases
class ProviderNotConfiguredError(Exception):
    """Raised when AI provider is not configured - expected in test scenarios."""
    pass
```

```python
# In utils.py - update error handling
async def _generate_summary(context, text, plugin, model_name=None):
    """Generate a concise summary of the text."""
    try:
        # First check if provider exists
        if not hasattr(context, 'get_provider') or context.get_provider() is None:
            raise ProviderNotConfiguredError("No AI provider configured")
            
        response = await plugin.chat(context, messages=[...])
        # ... rest of implementation
        
    except ProviderNotConfiguredError:
        # Don't log - let caller handle
        raise
    except Exception as e:
        # Real errors get logged
        logger.error(f"Unexpected error generating summary: {e}", exc_info=True)
        raise
```

### Configuration Schema Update

```python
class ContentSummarizeConfig(BaseModel):
    """Configuration for content summarization."""
    temperature: float = Field(0.3, description="Temperature for AI generation")
    max_themes: int = Field(5, description="Maximum number of themes")
    model: Optional[str] = Field(None, description="Specific model to use")
    mock_mode: bool = Field(False, description="Use mock mode instead of real provider")
```

### Key Implementation Points

1. **Explicit mock_mode flag**: Allows intentional mock usage
2. **Provider availability check**: Detect missing provider early
3. **Custom exception**: Distinguish expected vs unexpected cases
4. **Appropriate log levels**: INFO for expected, ERROR for unexpected
5. **No stack traces**: For expected scenarios

## Cross-Task Validation

### Dependencies
- ExecutionContext provider delegation (TASK-20250126-01)

### Dependents
- Any code running content-summarize in tests
- Offline pipeline execution

### Shared Conventions
- Provider access patterns
- Mock mode configuration pattern
- Error handling strategies

### Interface Compatibility  
- No breaking changes to plugin API
- Config remains backward compatible
- Output format unchanged

## Parent/Sub Tasks

- Parent Task: None
- Sub Tasks: None
- Dependencies: TASK-20250126-01 (for consistent provider access)

## Risk Mitigation

1. **Risk**: Hiding real errors
   - **Mitigation**: Only suppress expected errors, log unexpected ones
   
2. **Risk**: Breaking existing tests
   - **Mitigation**: Maintain same behavior, just adjust logging
   
3. **Risk**: Performance impact
   - **Mitigation**: Early checks minimize overhead

## Success Metrics

- Zero ERROR logs during normal test runs
- Mock mode clearly indicated in logs
- Real errors still visible
- Test output clarity improved
- No functionality regression

## Notes

This improvement focuses on developer experience by reducing log noise during testing while maintaining visibility for real issues. The pattern of distinguishing between expected and unexpected error cases is a best practice that should be applied to other plugins as well.

The key principle is: "Expected scenarios should not generate error logs." Missing providers during testing is expected, so it should be handled gracefully at INFO level, not ERROR level with stack traces.