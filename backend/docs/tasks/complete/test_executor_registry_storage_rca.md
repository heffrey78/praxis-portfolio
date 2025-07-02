# Root Cause Analysis: test_executor_registry_storage

## Phase 1: Initial Assessment and Categorization

### Context Gathering
- **Test location**: tests/plugins/core/test_agent_integration.py:221
- **Test purpose**: Verify that agent executors are properly stored in and retrieved from the registry
- **Error**: Unknown from pytest output - need to run test

### Failure Type Categorization
- **Type**: Integration test for agent plugin
- **Category**: Registry storage mechanism
- **Severity**: Medium - Core functionality for agent suspension

## Phase 2: Systematic Investigation

### 5 Whys Analysis
1. **Why did the test fail?** → Need to check specific error
2. **Why might registry storage fail?** → Executor might not be stored correctly
3. **Why wouldn't it be stored?** → Registry implementation might have changed
4. **Why would implementation change?** → Recent refactoring or bug fixes
5. **Why wasn't test updated?** → Test assumptions might be outdated

### Test Flow Analysis
1. Clear registry before test
2. Create interactive agent plugin
3. Run plugin (expecting PluginSuspendedException)
4. Check executor was stored with correct ID
5. Verify executor has correct agent name
6. Clean up by removing executor

## Phase 3: Deep Dive Analysis

### Key Components
- `ExecutorRegistry`: Stores agent executors during suspension
- `AgentPlugin`: Creates executor and stores in registry
- Interactive mode triggers suspension
- Executor should be retrievable by ID

### Code Review
```python
# Test creates plugin with interactive mode
plugin = AgentPlugin(
    config={
        "mode": "interactive",
        "agent_config": {"name": "Registry Test Agent"},
    }
)

# Expects suspension with executor_id
executor_id = exc_info.value.suspend_info["executor_id"]
executor = ExecutorRegistry.get(executor_id)
```

## Phase 4: Resolution Strategy

### Investigation Needed
1. Run test to see specific failure
2. Check if ExecutorRegistry API changed
3. Verify suspend_info structure
4. Check agent plugin implementation

## Phase 5: Implementation

### Root Cause Identified
The test failed with: `AssertionError: assert 'Test Agent' == 'Registry Test Agent'`

The issue was that the test was using the shared `mock_openai_client` fixture which hardcodes the assistant name as "Test Agent", but the test expected "Registry Test Agent".

### Solution Applied
1. Removed dependency on `mock_openai_client` fixture
2. Created a custom mock within the test that returns the correct agent name
3. Mock now returns assistant with name="Registry Test Agent"

### Key Code Change
```python
# Create a custom mock that returns the right name
custom_client = AsyncMock()

# Mock assistant creation with the correct name
assistant = MagicMock()
assistant.id = "asst_test123"
assistant.name = "Registry Test Agent"  # Use the expected name
```

### Status
✅ FIXED - Test now passes successfully