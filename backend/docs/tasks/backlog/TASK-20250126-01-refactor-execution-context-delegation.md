# TASK-20250126-01 - Refactor ExecutionContext to Proper Delegation Pattern
Status: BACKLOG
Priority: HIGH
Assignee: Unassigned
Created: 2025-01-26
Updated: 2025-01-26

## User Story
As a pipeline developer
I want ExecutionContext to properly delegate all method calls to the wrapped PipelineContext
So that I don't need to manually add proxy methods for each new PipelineContext feature

## Acceptance Criteria
- ExecutionContext automatically delegates all PipelineContext methods without explicit implementation
- No more manual method additions like `get_provider()`, `set_provider()`, etc.
- Type safety is maintained - mypy passes without errors
- All existing functionality continues to work
- Performance impact is negligible (< 1% overhead)
- Clear documentation explains the delegation pattern

## Gherkin Scenarios
```gherkin
Feature: ExecutionContext Delegation

Scenario: Provider methods are automatically delegated
  Given an ExecutionContext wrapping a PipelineContext
  When I call context.get_provider()
  Then the call is delegated to the wrapped PipelineContext
  And no explicit get_provider method exists on ExecutionContext

Scenario: New PipelineContext methods work without modification
  Given a new method is added to PipelineContext
  When I call that method on ExecutionContext
  Then it automatically delegates to PipelineContext
  And no code changes are needed in ExecutionContext

Scenario: ExecutionContext-specific behavior is preserved
  Given ExecutionContext has resume-specific functionality
  When I access resume_data or is_resumed attributes
  Then these work as before without interference from delegation
```

## Testing & Validation Steps

### Unit Tests Required
```python
# test_execution_context_delegation.py
def test_automatic_delegation():
    """Test that all PipelineContext methods are delegated."""
    pipeline_ctx = PipelineContext(...)
    exec_ctx = ExecutionContext(pipeline_ctx, ...)
    
    # Get all public methods from PipelineContext
    pipeline_methods = [m for m in dir(pipeline_ctx) 
                       if not m.startswith('_') and callable(getattr(pipeline_ctx, m))]
    
    # Verify each is callable on ExecutionContext
    for method in pipeline_methods:
        assert hasattr(exec_ctx, method)
        assert callable(getattr(exec_ctx, method))

def test_delegation_preserves_behavior():
    """Test that delegated methods behave identically."""
    # Test provider methods
    provider = MockChatProvider()
    pipeline_ctx.set_provider(provider, "gpt-4")
    
    assert exec_ctx.get_provider() == provider
    assert exec_ctx.get_model() == "gpt-4"
    assert exec_ctx.has_provider is True

def test_performance_overhead():
    """Ensure delegation doesn't add significant overhead."""
    import timeit
    
    # Direct call timing
    direct_time = timeit.timeit(
        lambda: pipeline_ctx.get("key"), 
        number=100000
    )
    
    # Delegated call timing
    delegated_time = timeit.timeit(
        lambda: exec_ctx.get("key"),
        number=100000
    )
    
    # Allow max 1% overhead
    assert delegated_time < direct_time * 1.01
```

### Integration Tests
- Test suspend/resume flow with new delegation
- Verify checkpoint save/load works correctly
- Test with all existing pipelines

### Manual Testing Checklist
- [ ] Run interactive-agent-test pipeline
- [ ] Verify agent provider functionality works
- [ ] Test pipeline suspension and resume
- [ ] Check artifact saving functionality
- [ ] Verify no regression in existing features

## Behavioral Contract

### Inputs
- `pipeline_context`: The wrapped PipelineContext instance
- `task_id`: Task identifier
- `resume_data`: Optional data for resume scenarios
- `is_resumed`: Boolean flag for resume state

### Outputs
- All PipelineContext methods available transparently
- ExecutionContext-specific attributes preserved
- Type hints properly propagated

### State Transitions
- Construction: Wraps PipelineContext, sets resume state
- Method calls: Delegates to wrapped context
- Attribute access: Returns from self first, then delegates

### Integration Points
- Used by: DAGExecutor, InteractivePipelineExecutor, Orchestrator
- Wraps: PipelineContext
- Must maintain compatibility with all pipeline plugins

### Invariants
- ExecutionContext MUST expose all PipelineContext public methods
- Resume-specific attributes MUST take precedence over delegated ones
- Type safety MUST be maintained for static analysis

## Implementation Guide

### Option 1: `__getattr__` Magic Method (Recommended)
```python
class ExecutionContext:
    def __init__(self, pipeline_context: PipelineContext, ...):
        self._pipeline_context = pipeline_context
        self.task_id = task_id
        self.resume_data = resume_data
        self.is_resumed = is_resumed
    
    def __getattr__(self, name: str) -> Any:
        """Delegate attribute access to wrapped context."""
        # Check if it's a method/attribute of the wrapped context
        if hasattr(self._pipeline_context, name):
            attr = getattr(self._pipeline_context, name)
            # If it's a method, return a wrapper that maintains 'self'
            if callable(attr):
                def delegated(*args, **kwargs):
                    return attr(*args, **kwargs)
                return delegated
            return attr
        raise AttributeError(f"'{self.__class__.__name__}' has no attribute '{name}'")
    
    # Keep only ExecutionContext-specific methods
    def get_resume_data(self) -> Dict[str, Any]:
        return self.resume_data or {}
```

### Option 2: Dynamic Inheritance (Alternative)
```python
def create_execution_context(pipeline_context: PipelineContext, ...) -> ExecutionContext:
    """Factory that creates ExecutionContext with dynamic inheritance."""
    
    class DynamicExecutionContext(ExecutionContext, type(pipeline_context)):
        def __init__(self):
            ExecutionContext.__init__(self, ...)
            # Don't call PipelineContext.__init__ to avoid re-initialization
            self._pipeline_context = pipeline_context
    
    return DynamicExecutionContext()
```

### Type Hints Solution
```python
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    # Define protocol that combines both interfaces for type checking
    class ExecutionContextProtocol(Protocol):
        # ExecutionContext specific
        task_id: str
        resume_data: Optional[Dict[str, Any]]
        is_resumed: bool
        
        # All PipelineContext methods
        def get_provider(self) -> Optional[ChatProvider]: ...
        def set_provider(self, provider: ChatProvider, model: Optional[str] = None) -> None: ...
        def save_artifact(self, filename: str, content: Union[str, bytes], subdir: Optional[str] = None) -> Awaitable[str]: ...
        # ... etc
```

## Parent/Sub Tasks
- Parent Task: None (root cause fix)
- Sub Tasks: 
  - Update all ExecutionContext usages after refactor
  - Update type hints across codebase
- Dependencies: None

## Cross-Task Validation
- Interfaces this exposes: Same as PipelineContext
- Integration points: All pipeline execution paths
- Shared conventions: Context API must remain stable
- Compatibility: Must be backward compatible
- Breaking changes: None if implemented correctly

## Notes for Implementation
- Start with Option 1 (`__getattr__`) as it's cleaner
- Extensive testing is critical - this is core infrastructure
- Consider adding debug logging for delegated calls during development
- Update documentation to explain the delegation pattern
- Consider creating a generic DelegatingWrapper class for reuse

## Definition of Done
- [ ] ExecutionContext uses delegation pattern
- [ ] All manual proxy methods removed
- [ ] Type checking passes (mypy, pyright)
- [ ] All tests pass (unit, integration, e2e)
- [ ] Performance overhead < 1%
- [ ] Documentation updated
- [ ] Code reviewed and approved