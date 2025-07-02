# TASK-20250126-01 - Fix ExecutionContext Provider Delegation to PipelineContext

Status: BACKLOG
Priority: HIGH
Assignee: Unassigned
Created: 2025-01-26
Updated: 2025-01-26

## User Story

As a pipeline developer
I want ExecutionContext to properly delegate provider operations to the wrapped PipelineContext
So that provider state remains consistent throughout pipeline execution

## Background

The ExecutionContext was introduced as a wrapper around PipelineContext to provide a formal execution context with additional features. However, the provider methods (`get_provider` and `set_provider`) currently store provider state locally in ExecutionContext rather than delegating to the wrapped PipelineContext. This creates state synchronization issues where:

1. Provider set on ExecutionContext is not visible to code accessing PipelineContext directly
2. Provider set on PipelineContext is not visible through ExecutionContext
3. State divergence can occur during pipeline execution

## Acceptance Criteria

- ExecutionContext.get_provider() delegates to wrapped PipelineContext.get_provider()
- ExecutionContext.set_provider() delegates to wrapped PipelineContext.set_provider()
- No local provider state is stored in ExecutionContext
- All existing tests pass
- New tests verify delegation behavior
- Provider state remains consistent regardless of access path

## Gherkin Scenarios

```gherkin
Feature: ExecutionContext Provider Delegation

Scenario: Getting provider delegates to PipelineContext
  Given an ExecutionContext wrapping a PipelineContext
  And the PipelineContext has a provider set to "OpenAIProvider"
  When I call get_provider() on the ExecutionContext
  Then it should return "OpenAIProvider"

Scenario: Setting provider delegates to PipelineContext
  Given an ExecutionContext wrapping a PipelineContext
  When I call set_provider("AnthropicProvider", "claude-3") on the ExecutionContext
  And I call get_provider() on the PipelineContext
  Then it should return "AnthropicProvider"
  And the model should be "claude-3"

Scenario: Provider state consistency
  Given an ExecutionContext wrapping a PipelineContext
  When I set provider on ExecutionContext to "ProviderA"
  And I set provider on PipelineContext to "ProviderB"
  And I call get_provider() on the ExecutionContext
  Then it should return "ProviderB"
  And both should reference the same provider instance
```

## Testing & Validation Steps

### Unit Tests
1. Test ExecutionContext.get_provider() delegation
2. Test ExecutionContext.set_provider() delegation
3. Test provider state consistency between contexts
4. Test model parameter passing
5. Test None provider handling

### Integration Tests
1. Test pipeline execution with provider switching
2. Test agent plugin accessing provider through different contexts
3. Test content-summarize plugin with ExecutionContext provider

### Manual Testing Checklist
- [ ] Run agent plugin with ExecutionContext
- [ ] Verify provider is accessible in nested plugin calls
- [ ] Test interactive mode with provider switching
- [ ] Verify no AttributeError when accessing provider

## Behavioral Contract

### Inputs
- `provider`: ChatProvider instance or None
- `model`: Optional[str] - model identifier

### Outputs
- `get_provider()`: Returns ChatProvider instance or None
- `set_provider()`: No return value (void)

### State Transitions
- Provider state is stored only in PipelineContext
- ExecutionContext acts as pure delegation layer
- No local caching or state storage

### Integration Points
- PipelineContext: Target for all delegated calls
- PluginBase: Consumers of provider through context
- Agent plugins: Heavy users of provider functionality

## Implementation Guide

### Current Code (Problematic)
```python
# In ExecutionContext class
def get_provider(self) -> Optional["ChatProvider"]:
    """Get the current AI provider."""
    return self._provider  # Local storage - BAD

def set_provider(self, provider: "ChatProvider", model: Optional[str] = None) -> None:
    """Set the AI provider and optional model for this context."""
    self._provider = provider  # Local storage - BAD
    self._model = model
```

### Target Implementation
```python
# In ExecutionContext class
def get_provider(self) -> Optional["ChatProvider"]:
    """Get the current AI provider from wrapped context."""
    # Delegate to wrapped PipelineContext
    if hasattr(self, '_pipeline_context') and self._pipeline_context:
        return self._pipeline_context.get_provider()
    return None

def set_provider(self, provider: "ChatProvider", model: Optional[str] = None) -> None:
    """Set the AI provider on wrapped context."""
    # Delegate to wrapped PipelineContext
    if hasattr(self, '_pipeline_context') and self._pipeline_context:
        self._pipeline_context.set_provider(provider, model)
    else:
        # Store temporarily until pipeline context is available
        # This handles edge case during initialization
        self._pending_provider = (provider, model)

def get_model(self) -> Optional[str]:
    """Get the current model identifier from wrapped context."""
    if hasattr(self, '_pipeline_context') and self._pipeline_context:
        return self._pipeline_context.get_model()
    return None
```

### Key Implementation Details

1. **Add _pipeline_context reference**: ExecutionContext needs a reference to the wrapped PipelineContext
2. **Remove local provider storage**: Remove `_provider` and `_model` fields from ExecutionContext
3. **Handle initialization edge case**: During construction, PipelineContext might not be available yet
4. **Null safety**: Check for None references before delegation
5. **Backward compatibility**: Ensure existing code continues to work

### Migration Steps

1. Add `_pipeline_context` field to ExecutionContext
2. Update `create_execution_context` to set pipeline context reference
3. Modify provider methods to delegate
4. Remove local provider fields
5. Update tests to verify delegation
6. Run full test suite
7. Test with real pipelines

## Cross-Task Validation

### Dependencies
- None - this is a foundational fix

### Dependents
- Agent plugin functionality
- Content-summarize plugin
- Any plugin using provider through ExecutionContext

### Shared Conventions
- Provider access pattern through context
- Delegation pattern for context wrappers
- Null safety checks

### Interface Compatibility
- Must maintain exact same public API
- No breaking changes to method signatures
- Preserve all existing behavior

## Parent/Sub Tasks

- Parent Task: None
- Sub Tasks: None
- Dependencies: None

## Risk Mitigation

1. **Risk**: Breaking existing plugin provider access
   - **Mitigation**: Comprehensive test coverage before changes
   
2. **Risk**: Initialization order issues
   - **Mitigation**: Handle pending provider storage during init
   
3. **Risk**: Performance impact from delegation
   - **Mitigation**: Direct delegation has minimal overhead

## Success Metrics

- All existing tests pass
- No AttributeError exceptions in provider access
- Provider state consistency verified in integration tests
- Zero regression in plugin functionality

## Notes

This fix addresses a design flaw where ExecutionContext was storing its own provider state instead of properly delegating to the wrapped PipelineContext. The solution is straightforward but requires careful testing to ensure no regressions in the many plugins that depend on provider access.

The key insight is that ExecutionContext should be a pure wrapper/adapter, not a state holder. All actual state should live in PipelineContext to maintain a single source of truth.