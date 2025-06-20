# TASK-20250120-09 - Add Critical Missing Tests and Fix Brittle Test Patterns
Status: BACKLOG
Priority: HIGH
Assignee: TBD
Created: 2025-01-20
Updated: 2025-01-20

## User Story
As a developer maintaining Praxis
I want comprehensive test coverage that tests behavior not implementation
So that I can refactor confidently without breaking functionality or tests

## Current Problem Understanding

The test suite has two major categories of issues:

### 1. Critical Missing Tests
Tests that would catch real bugs and regressions:
- **Concurrency**: No tests for concurrent plugin execution, race conditions
- **Sandbox**: Missing edge cases, restoration verification, resource limits
- **Robustness**: No tests for malformed manifests, error propagation
- **CLI**: Missing failure mode tests, exit codes, error handling
- **ArtifactManager**: No concurrent access tests, lock cleanup verification
- **Providers**: Missing config validation and env var interpolation tests
- **API**: No end-to-end tests for GraphQL/REST endpoints
- **TypeRegistry**: Missing auto-mapping tests
- **FileWatcher**: No tests for reload behavior, thread cleanup
- **Security**: Missing audit log verification

### 2. Brittle Tests
Tests that break on refactoring despite behavior being unchanged:
- **Private attribute access**: Tests reaching into `_state`, `_registry`, etc.
- **Implementation mocking**: Patching private methods instead of using public APIs
- **Mixed concerns**: Large integration tests without clear AAA structure
- **Debug noise**: Print statements and excessive logging in tests

### Key Affected Files
Missing tests affect:
- Plugin execution concurrency
- Sandbox security boundaries
- Resource management
- API contracts

Brittle tests in:
- `tests/core/test_dag_executor_integration.py`
- `tests/core/test_loop_execution_strategy.py`
- `tests/core/test_local_folder_plugin_loader.py`
- `tests/core/test_plugin_loader_base.py`
- `tests/core/test_package_plugin_loader.py`

## Acceptance Criteria
- [ ] All critical missing tests implemented
- [ ] Brittle tests refactored to test behavior only
- [ ] Tests follow AAA (Arrange-Act-Assert) pattern
- [ ] No tests access private attributes
- [ ] All tests can survive internal refactoring
- [ ] Test coverage increased to 85%+ for critical paths
- [ ] Concurrent operations properly tested
- [ ] Security boundaries verified

## Gherkin Scenarios

```gherkin
Feature: Robust Test Coverage

Scenario: Concurrent plugin execution safety
  Given two plugins that modify shared state
  When they execute concurrently
  Then each should complete without interference
  And no race conditions should occur
  And results should be deterministic

Scenario: Sandbox restoration after errors
  Given a sandboxed plugin that crashes
  When the sandbox cleanup runs
  Then all monkey patches should be restored
  And the global state should be unchanged
  And subsequent plugins should work normally

Scenario: Resilient manifest loading
  Given a directory with one malformed and two valid manifests
  When the plugin loader discovers plugins
  Then the two valid plugins should load successfully
  And the malformed one should log an error
  And the system should remain stable

Scenario: API contract validation
  Given a GraphQL query for plugin execution
  When the request is processed
  Then the response schema should match the contract
  And errors should follow GraphQL conventions
  And authentication should be enforced
```

## Testing & Validation Steps

### New Tests Required

#### 1. Concurrency Tests
```python
async def test_concurrent_plugin_execution():
    """Verify plugins can execute concurrently without interference."""
    executor = PluginExecutor()
    
    # Run 10 plugins concurrently
    tasks = [
        executor.execute_plugin(f"plugin_{i}", {})
        for i in range(10)
    ]
    results = await asyncio.gather(*tasks)
    
    # Verify all succeeded and no shared state corruption
    assert all(r.success for r in results)
    assert len(set(r.task_id for r in results)) == 10
```

#### 2. Sandbox Edge Cases
```python
async def test_sandbox_restoration_on_error():
    """Verify sandbox restores state even on errors."""
    original_open = builtins.open
    
    with pytest.raises(Exception):
        async with PluginSandbox(capabilities=set()):
            raise Exception("Simulated error")
    
    # Verify restoration
    assert builtins.open is original_open
```

#### 3. Resource Limit Tests
```python
async def test_resource_monitor_limits():
    """Verify resource limits are enforced."""
    monitor = ResourceMonitor(max_memory_mb=10, timeout_seconds=1)
    
    with pytest.raises(ResourceLimitExceeded):
        async with monitor:
            # Allocate excessive memory
            data = bytearray(20 * 1024 * 1024)  # 20MB
```

### Brittle Test Refactoring

#### Before (Brittle)
```python
def test_dag_executor():
    executor = DAGExecutor()
    # BAD: Accessing private state
    assert executor._state == "initialized"
    assert len(executor._registry._plugin_info) == 0
```

#### After (Robust)
```python
def test_dag_executor():
    executor = DAGExecutor()
    # GOOD: Test observable behavior
    result = await executor.execute(dag)
    assert result.status == "completed"
    assert len(result.executed_steps) == 3
```

### Performance Criteria
- Test suite runs in < 5 minutes
- Concurrent tests complete in < 10 seconds
- No flaky tests due to timing issues

## Implementation Plan

### Phase 1: Add Missing Critical Tests (Week 1)

#### Day 1-2: Concurrency & Thread Safety
1. Create `test_concurrency.py` with concurrent execution tests
2. Add race condition tests for shared resources
3. Test thread-safe operations in TypeRegistry, ArtifactManager

#### Day 3-4: Security & Sandbox
1. Add comprehensive sandbox restoration tests
2. Create resource limit enforcement tests
3. Add audit logging verification tests
4. Test concurrent sandbox activation

#### Day 5: CLI & Error Handling
1. Add CLI failure mode tests
2. Test exit codes for various error conditions
3. Verify error messages and stack traces

### Phase 2: Add Missing Integration Tests (Week 2)

#### Day 1-2: API Tests
1. Create end-to-end GraphQL tests
2. Add REST API contract tests
3. Test authentication and authorization
4. Verify response schemas

#### Day 3-4: Provider & Configuration
1. Add provider config validation tests
2. Test environment variable interpolation
3. Test invalid configuration rejection
4. Add ServiceRegistry tests

#### Day 5: File Operations
1. Add file watcher tests
2. Test reload on file change
3. Verify thread cleanup

### Phase 3: Refactor Brittle Tests (Week 3)

#### Day 1: DAG Executor Tests
1. Remove private attribute access
2. Create public API for state inspection
3. Split large integration test into focused units

#### Day 2: Loop Strategy Tests
1. Remove private method patches
2. Test observable behavior only
3. Use public APIs for verification

#### Day 3-4: Plugin Loader Tests
1. Remove implementation detail assertions
2. Focus on plugin discovery behavior
3. Reduce filesystem scaffolding

#### Day 5: Cleanup & Documentation
1. Remove debug prints from tests
2. Update testing guide with examples
3. Add CI checks for test quality

## Parent/Sub Tasks
- Parent Task: Code quality improvement initiative
- Related: All code smell tasks (tests verify fixes work)

## Cross-Task Validation
- Depends on: Code smell fixes may require test updates
- Blocks: Safe refactoring of any component
- Integration: CI/CD pipeline enhancement

## Testing Best Practices Checklist
- [ ] Follow AAA pattern strictly
- [ ] One assertion per test (or logical group)
- [ ] Test behavior, not implementation
- [ ] No private attribute access
- [ ] Minimal mocking (prefer real objects)
- [ ] Clear test names describing behavior
- [ ] Fast, isolated, repeatable tests
- [ ] No debug prints in committed tests

## Code References
- `docs/testing.md` - Testing guidelines to follow
- Missing test locations identified above
- Brittle test files listed above

## Success Metrics
- Test coverage > 85% for critical paths
- Zero flaky tests in CI
- All tests pass after internal refactoring
- Test execution time < 5 minutes
- Clear separation of unit/integration/e2e tests

## Example Test Structure
```python
# Good test following AAA pattern
async def test_plugin_executor_handles_missing_plugin():
    """When executing a non-existent plugin, should return clear error."""
    # Arrange
    executor = PluginExecutor()
    plugin_name = "non_existent_plugin"
    
    # Act
    result = await executor.execute_plugin(plugin_name, {})
    
    # Assert
    assert not result.success
    assert "Plugin not found" in result.error
    assert result.task_id is not None
```