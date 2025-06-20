# TASK-20250120-01 - Fix Event Loop Management Issues
Status: COMPLETE
Priority: HIGH
Assignee: Claude
Created: 2025-01-20
Updated: 2025-01-20
Completed: 2025-01-20

## User Story
As a developer using Praxis
I want the plugin execution system to properly manage async/sync contexts
So that plugins work correctly in both CLI and server environments without hidden failures

## Current Problem Understanding

The plugin execution system has critical event loop management issues that cause:
1. **Silent failures in FastAPI/uvicorn**: When called from inside an active event loop (like FastAPI), plugin discovery is skipped entirely
2. **DIY event loop creation**: Creates new event loops when not in async context, violating Python async best practices
3. **Inconsistent behavior**: Same code behaves differently in CLI vs server contexts

### Key Affected Files
- `src/core/plugin_executor.py:136-147` - Main event loop management problem
- `src/core/sandboxed_plugin_executor.py` - Similar event loop issues
- CLI commands that use synchronous wrappers around async code

## Acceptance Criteria
- [ ] PluginExecutor.execute_plugin() is a proper async coroutine that always uses await
- [ ] No manual event loop creation or detection code remains
- [ ] Plugin discovery works identically in CLI and server contexts
- [ ] All CLI commands use Typer's async support properly
- [ ] No synchronous wrappers around async functions
- [ ] Tests pass in both sync and async contexts
- [ ] Performance is maintained or improved

## Gherkin Scenarios

```gherkin
Feature: Consistent Plugin Execution

Scenario: Plugin execution in CLI context
  Given I have a valid plugin "text_processor"
  When I execute it via CLI command "praxis plugin run text_processor"
  Then the plugin should execute successfully
  And plugin discovery should complete
  And all outputs should be saved

Scenario: Plugin execution in FastAPI context
  Given I have a FastAPI server running with active event loop
  When I call the plugin execution endpoint
  Then the plugin should execute successfully
  And plugin discovery should complete
  And behavior should match CLI execution exactly

Scenario: Concurrent plugin execution
  Given I have multiple plugins to execute
  When I execute them concurrently from async context
  Then all plugins should execute without interference
  And no event loop errors should occur
```

## Testing & Validation Steps

### Unit Tests Required
- Test PluginExecutor in both sync and async contexts
- Test concurrent plugin execution
- Mock event loop scenarios to verify proper handling
- Test plugin discovery in active event loop

### Integration Tests Required
- End-to-end test running plugins via CLI
- End-to-end test running plugins via API
- Test multiple concurrent plugin executions
- Verify identical behavior across contexts

### Manual Testing Checklist
- [ ] Run all existing CLI commands and verify they work
- [ ] Start FastAPI server and execute plugins via API
- [ ] Execute multiple plugins concurrently
- [ ] Verify no deprecation warnings about event loops

### Performance Criteria
- Plugin execution time should not increase
- Concurrent execution should show linear scaling
- Memory usage should remain constant

## Behavioral Contract

### Inputs
- Plugin name (string)
- Plugin parameters (dict)
- Execution context (optional)
- Task ID (optional)

### Outputs
- Success: PluginExecutionResponse with outputs and artifacts
- Failure: Proper exception with full traceback
- No silent failures or skipped operations

### State Transitions
- Plugin state: discovered → loaded → executing → completed/failed
- No shortcuts or skips based on event loop state

### Integration Points
- DAGExecutor must await plugin execution
- FastAPI endpoints must properly await
- CLI must use asyncio.run() at top level only

## Implementation Plan

### Step 1: Make PluginExecutor fully async
1. Remove event loop detection in `plugin_executor.py:136-147`
2. Make `execute_plugin()` always async
3. Remove `asyncio.run()` calls from inside the class
4. Update all callers to use await

### Step 2: Update CLI commands
1. Convert CLI commands to async using Typer's support:
   ```python
   @app.command()
   async def run(...):
       outputs = await executor.execute_plugin(...)
   ```
2. Let Typer handle `asyncio.run()` at the top level

### Step 3: Fix plugin discovery
1. Ensure `_ensure_plugins_discovered()` is always called
2. Make discovery methods async if needed
3. Remove any sync wrappers

### Step 4: Update tests
1. Use `pytest-asyncio` for async test support
2. Update existing tests to await async methods
3. Add new tests for concurrent execution

### Step 5: Update sandboxed executor
1. Apply same async-first pattern
2. Remove event loop management code
3. Ensure consistency with main executor

## Parent/Sub Tasks
- Parent Task: Code smell remediation initiative
- Sub Tasks: 
  - TASK-20250120-07 (sync operations in async code) is related
  - May require updates to DAGExecutor integration

## Cross-Task Validation
- Interfaces this exposes: Async PluginExecutor.execute_plugin()
- Integration points: DAGExecutor, FastAPI endpoints, CLI commands
- Breaking changes: All callers must use await (major version bump)
- Compatibility: Provide migration guide for external users

## Migration Guide Notes
- Document the async-only API change
- Provide examples for updating existing code
- Note the removal of sync wrappers
- Explain benefits of consistent behavior

## Security Considerations
- Ensure no race conditions in concurrent execution
- Validate thread safety of shared resources
- Maintain existing sandbox protections

## Code References
- `src/core/plugin_executor.py:136-147` - Event loop detection to remove
- `src/core/plugin_executor.py:552-555` - Exception handling to improve
- CLI commands using sync wrappers to update
- FastAPI endpoints that call executor