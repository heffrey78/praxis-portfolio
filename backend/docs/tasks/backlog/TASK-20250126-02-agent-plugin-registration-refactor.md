# TASK-20250126-02 - Refactor Agent Plugin Registration to __init__.py

Status: BACKLOG
Priority: MEDIUM  
Assignee: Unassigned
Created: 2025-01-26
Updated: 2025-01-26

## User Story

As a system architect
I want plugin registration to happen in the plugin's __init__.py file
So that heavy plugin modules are not imported during unrelated imports

## Background

Currently, there appears to be a stub AgentPlugin in pipeline_plugin_factory.py that conflicts with the real AgentPlugin implementation. Additionally, plugin registration should follow the pattern of being done in the plugin's __init__.py file to avoid importing heavy dependencies when they're not needed.

The current setup can cause:
1. Import performance issues
2. Circular dependency risks  
3. Confusion about which AgentPlugin is the real implementation
4. Potential registration conflicts

## Acceptance Criteria

- Agent plugin registration moved to src/plugins/core/agent/__init__.py
- Stub AgentPlugin removed from pipeline_plugin_factory.py
- No heavy imports during plugin discovery phase
- Step registry correctly registers the real AgentPlugin
- All existing agent functionality continues to work
- Import performance improved or unchanged

## Gherkin Scenarios

```gherkin
Feature: Optimized Agent Plugin Registration

Scenario: Plugin registration without heavy imports
  Given the agent plugin package is imported
  When the __init__.py file executes
  Then the plugin should be registered with step registry
  And the heavy plugin.py module should not be imported yet

Scenario: Lazy loading of plugin implementation
  Given the agent plugin is registered
  When a pipeline actually uses the agent step
  Then the plugin.py module should be imported
  And the full AgentPlugin class should be available

Scenario: No registration conflicts
  Given the system starts up
  When all plugins are discovered and registered
  Then there should be only one "agent" entry in step registry
  And it should point to the real AgentPlugin class
```

## Testing & Validation Steps

### Unit Tests
1. Test plugin registration without importing plugin.py
2. Test lazy loading of plugin implementation
3. Test no duplicate registrations
4. Test import time performance

### Integration Tests  
1. Test agent plugin discovery during startup
2. Test agent plugin instantiation when used
3. Test no conflicts with pipeline_plugin_factory
4. Test with multiple plugin registrations

### Manual Testing Checklist
- [ ] Verify faster startup time
- [ ] Check agent plugin is available in step registry
- [ ] Run agent-based pipelines successfully
- [ ] Verify no import errors or warnings

## Behavioral Contract

### Inputs
- Plugin package import

### Outputs  
- Plugin registered in global step registry
- No heavy imports during registration

### State Transitions
- Step registry updated with agent -> AgentPlugin mapping
- Plugin module not loaded until first use

### Integration Points
- Step Registry: Target for registration
- Plugin Discovery: Must find and import __init__.py
- Pipeline Executor: Must be able to instantiate plugin

## Implementation Guide

### Current Problematic Structure

```python
# In pipeline_plugin_factory.py (BAD - Remove this)
class AgentPlugin(PluginBase):
    """Stub implementation for agent plugins."""
    # This conflicts with real implementation!
```

```python
# In src/plugins/core/agent/__init__.py (Current)
from .plugin import AgentPlugin
__all__ = ["AgentPlugin"]
# Missing registration!
```

### Target Implementation

```python
# In src/plugins/core/agent/__init__.py
"""Agent plugin for interactive Q&A dialogues."""

# Lazy imports to avoid loading heavy dependencies
def _register_plugin():
    """Register agent plugin with step registry."""
    try:
        from src.core.step_registry import get_global_step_registry
        
        # Only import the class when registering
        from .plugin import AgentPlugin
        
        # Register with step registry
        registry = get_global_step_registry()
        if not registry.has_plugin("agent"):
            registry.register_plugin("agent", AgentPlugin)
            
    except ImportError:
        # During testing or when step registry not available
        pass

# Register on import
_register_plugin()

# Public API - lazy import
__all__ = ["AgentPlugin"]

def __getattr__(name):
    """Lazy load AgentPlugin only when accessed."""
    if name == "AgentPlugin":
        from .plugin import AgentPlugin
        return AgentPlugin
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
```

### Implementation Steps

1. **Remove stub AgentPlugin**
   ```python
   # In pipeline_plugin_factory.py
   # DELETE the entire AgentPlugin class (lines ~212-232)
   ```

2. **Update agent __init__.py** with registration code above

3. **Ensure plugin discovery imports __init__.py files**
   ```python
   # Plugin discovery should do:
   import importlib
   module = importlib.import_module(f"src.plugins.core.{plugin_name}")
   ```

4. **Add registration guard** to prevent double registration

5. **Test lazy loading** works correctly

### Key Considerations

1. **Import Order**: Step registry must be available before plugin registration
2. **Error Handling**: Gracefully handle missing dependencies
3. **Testing**: Mock step registry for unit tests  
4. **Performance**: Measure import time improvement
5. **Compatibility**: Ensure no breaking changes

## Cross-Task Validation

### Dependencies
- Step Registry must be initialized first
- Plugin discovery mechanism must be working

### Dependents  
- All pipelines using agent steps
- Interactive pipeline executor
- Agent-based tests

### Shared Conventions
- Plugin registration in __init__.py pattern
- Lazy loading for heavy modules
- Step registry as central plugin repository

### Interface Compatibility
- No changes to plugin API
- No changes to how plugins are used
- Only changes to registration mechanism

## Parent/Sub Tasks

- Parent Task: None
- Sub Tasks: 
  - Remove stub AgentPlugin from pipeline_plugin_factory.py
  - Implement lazy loading in agent __init__.py
  - Update plugin discovery if needed
- Dependencies: None

## Risk Mitigation

1. **Risk**: Breaking existing agent functionality
   - **Mitigation**: Comprehensive testing before deployment
   
2. **Risk**: Import order dependencies
   - **Mitigation**: Add try/except blocks and logging
   
3. **Risk**: Performance regression  
   - **Mitigation**: Benchmark import times before/after

## Success Metrics

- Import time reduced by at least 20%
- No duplicate agent plugin registrations
- All agent tests pass
- No import errors in any configuration

## Notes

This refactoring follows Python best practices for plugin systems where registration happens at import time but actual implementation is lazily loaded. This pattern is used by many Python frameworks like Django, Flask, and Pytest.

The key insight is separating plugin registration (lightweight) from plugin implementation (potentially heavyweight). This allows the system to discover available plugins quickly without paying the cost of importing all their dependencies.

The conflicting stub AgentPlugin in pipeline_plugin_factory.py appears to be leftover code from an earlier implementation and should be removed to avoid confusion.