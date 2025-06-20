# TASK-20250120-02 - Fix Global Monkey-Patching in Plugin Sandbox
Status: ACTIVE
Priority: HIGH
Assignee: Claude
Created: 2025-01-20
Updated: 2025-01-20

## User Story
As a system administrator running Praxis
I want the plugin sandbox to use proper context managers instead of global patches
So that concurrent sandboxes don't interfere and the system remains stable even on errors

## Current Problem Understanding

The plugin sandbox has critical security and stability issues:
1. **Global interpreter state modification**: Patches builtins (open, os.listdir, socket, etc.) affecting the entire Python process
2. **No guaranteed restoration**: If activate() crashes, the entire process remains crippled
3. **Race conditions**: Multiple concurrent sandboxes share `_original_functions` dict
4. **Incomplete coverage**: Some operations (pathlib edge cases) might bypass patches
5. **Hard-coded allowlists**: Environment variable allowlist breaks with new libraries

### Key Affected Files
- `src/core/plugin_sandbox.py:193-360` - Global monkey-patching implementation
- `src/core/plugin_sandbox.py:310-321` - Hard-coded environment allowlist
- `src/core/sandboxed_plugin_executor.py` - Uses the sandbox

## Acceptance Criteria
- [ ] Replace global patches with context manager pattern
- [ ] Guarantee restoration even if errors occur during activation
- [ ] Support concurrent sandboxes without interference
- [ ] Complete coverage of all file/network/process operations
- [ ] Flexible environment variable handling (no hard-coded lists)
- [ ] All existing security restrictions maintained
- [ ] Performance impact < 5% overhead

## Gherkin Scenarios

```gherkin
Feature: Safe Plugin Sandboxing

Scenario: Sandbox activation with error handling
  Given I have a plugin that requires sandboxing
  When the sandbox activation encounters an error
  Then all patches should be automatically restored
  And the global interpreter state should be unchanged
  And the error should propagate with proper context

Scenario: Concurrent sandbox execution
  Given I have two plugins running concurrently
  When both activate their sandboxes simultaneously
  Then each sandbox should operate independently
  And no race conditions should occur
  And both should restore cleanly on completion

Scenario: Complete file operation coverage
  Given I have a sandboxed plugin
  When it attempts file operations via open(), pathlib, os.open, etc.
  Then all operations should be intercepted
  And capability checks should be enforced consistently
  And no bypass methods should exist

Scenario: Dynamic environment variable access
  Given I have a plugin needing a new environment variable
  When it reads the variable not in the old allowlist
  Then the read should succeed if it's not sensitive
  And writes should still be blocked
  And no hard-coded list maintenance needed
```

## Testing & Validation Steps

### Unit Tests Required
- Test context manager enter/exit behavior
- Test error handling during activation
- Test concurrent sandbox instances
- Test all file operation methods are patched
- Test environment variable filtering logic
- Mock various failure scenarios

### Integration Tests Required
- Run multiple sandboxed plugins concurrently
- Test sandbox with real file operations
- Test network operation blocking
- Test subprocess blocking
- Verify audit logging still works

### Manual Testing Checklist
- [ ] Run sandboxed plugin and verify restrictions
- [ ] Force error during activation, check restoration
- [ ] Run concurrent sandboxed operations
- [ ] Test with various file access patterns
- [ ] Verify performance impact is acceptable

### Performance Criteria
- Sandbox activation < 1ms
- No noticeable impact on plugin execution
- Memory usage stable with many sandboxes
- Context switching overhead minimal

## Behavioral Contract

### Context Manager Interface
```python
async with PluginSandbox(capabilities, audit_log_path) as sandbox:
    # Patches active only within this context
    result = await plugin.execute()
# Patches guaranteed restored here
```

### Inputs
- capabilities: Set of allowed operations
- audit_log_path: Optional path for security logging
- plugin_context: Execution context information

### Outputs
- Success: Clean enter/exit of context
- Failure: All patches restored before exception propagates
- Audit log entries for all blocked operations

### State Transitions
- Sandbox: inactive → activating → active → deactivating → inactive
- No global state modifications persist

### Integration Points
- SandboxedPluginExecutor must use new context manager
- ResourceMonitor continues to work alongside
- Audit logging remains functional

## Implementation Plan

### Step 1: Create PatchContext base class
```python
class PatchContext:
    def __init__(self, target, attribute, replacement):
        self.target = target
        self.attribute = attribute
        self.replacement = replacement
        self.original = None
    
    def __enter__(self):
        self.original = getattr(self.target, self.attribute)
        setattr(self.target, self.attribute, self.replacement)
        
    def __exit__(self, *args):
        setattr(self.target, self.attribute, self.original)
```

### Step 2: Create CompositePatcher
```python
class CompositePatcher(contextlib.ExitStack):
    def __init__(self, patches: List[PatchContext]):
        super().__init__()
        self.patches = patches
    
    def __enter__(self):
        super().__enter__()
        for patch in self.patches:
            self.enter_context(patch)
        return self
```

### Step 3: Refactor PluginSandbox
1. Remove `activate()` and `deactivate()` methods
2. Implement `__enter__` and `__exit__` methods
3. Build patches list in `__init__`
4. Use CompositePatcher for atomic activation

### Step 4: Update environment filtering
1. Remove hard-coded allowlist
2. Implement smart filtering:
   - Allow reads for non-sensitive vars
   - Block writes to all vars
   - Check for common secret patterns

### Step 5: Add comprehensive patching
1. Ensure pathlib.Path methods covered
2. Add any missing file operations
3. Test for bypass methods

### Step 6: Update SandboxedPluginExecutor
1. Use async context manager pattern
2. Remove manual activate/deactivate calls
3. Ensure proper error propagation

## Parent/Sub Tasks
- Parent Task: Code smell remediation initiative
- Related: Security hardening initiative

## Cross-Task Validation
- Interfaces changed: PluginSandbox becomes context manager
- Integration points: SandboxedPluginExecutor must be updated
- Breaking changes: activate/deactivate methods removed
- Migration: Provide adapter for legacy usage

## Security Considerations
- Must maintain all existing security guarantees
- Audit logging must remain complete
- No new attack vectors introduced
- Consider defense in depth approaches

## Code References
- `src/core/plugin_sandbox.py:193-360` - Monkey-patching to replace
- `src/core/plugin_sandbox.py:310-321` - Hard-coded allowlist to remove
- `src/core/sandboxed_plugin_executor.py` - Update to use context manager
- Tests that verify sandbox behavior need updates

## Example New Usage
```python
# Old way (problematic)
sandbox = PluginSandbox(capabilities)
sandbox.activate()  # Global patches applied
try:
    result = plugin.execute()
finally:
    sandbox.deactivate()  # May not run if error!

# New way (safe)
async with PluginSandbox(capabilities) as sandbox:
    result = await plugin.execute()
# Guaranteed cleanup
```