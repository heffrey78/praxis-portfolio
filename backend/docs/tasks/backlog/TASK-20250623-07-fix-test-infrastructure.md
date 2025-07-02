# TASK-20250623-07 - Fix Test Infrastructure Issues
Status: BACKLOG
Priority: HIGH
Assignee: TBD
Created: 2025-06-23
Updated: 2025-06-23

## User Story
As a developer
I want reliable and maintainable test infrastructure
So that I can write tests quickly and trust their results

## Problem Statement
**Current Situation**: Test infrastructure has multiple issues:
- Inconsistent fixture usage across tests
- Mock objects not properly configured
- Resource cleanup warnings from pytest
- Test isolation problems causing flaky tests
- Async test patterns used incorrectly
- Missing test utilities for common operations
- Poor test data management

**Desired Outcome**: Clean, reliable test infrastructure that makes writing tests easy and ensures test reliability.

**Impact of Not Solving**:
- Flaky tests reduce confidence
- Developers avoid writing tests
- CI/CD pipelines fail randomly
- Debugging test failures wastes time
- Test maintenance burden increases
- Coverage goals not met

## User Context
**Primary User Persona**:
- Role: Python Developer
- Technical Level: Intermediate to Advanced
- Use Frequency: Daily test writing
- Key Pain Points: Flaky tests, complex setup, unclear patterns

**Secondary Users**:
- QA engineers writing integration tests
- New developers learning the codebase
- CI/CD maintainers dealing with failures
- Code reviewers checking test quality

## Business Requirements
**Strategic Alignment**: Quality tests enable confident deployment

**Success Metrics**:
- Quantitative: Zero flaky tests in CI
- Quantitative: 50% reduction in test setup code
- Quantitative: All tests pass on first run
- Qualitative: Developers find tests easy to write

**ROI Justification**:
- 70% reduction in test maintenance time
- 90% reduction in false CI failures
- 60% faster test development
- Improved developer satisfaction

## Functional Requirements
**Core Functionality**:
1. Standardize fixture patterns
2. Fix async test handling
3. Implement proper cleanup
4. Create reusable test utilities
5. Establish test data management
6. Document testing patterns

**Testing Experience Journey**:
- Entry Point: Developer needs to write test
- Key Actions: Use standard fixtures, follow patterns
- Exit Point: Test passes reliably in all environments

## Technical Context
**Integration Points**:
- Pytest framework and plugins
- AsyncIO event loop handling
- File system and artifact management
- Mock and patch utilities
- Database/storage cleanup

**Data Requirements**:
- Test fixtures with proper lifecycle
- Mock data generators
- Cleanup tracking
- Resource management

**Performance Expectations**:
- Tests run quickly (<1s for unit tests)
- Proper parallelization support
- Minimal resource usage
- Clean shutdown

**Security Requirements**:
- Test data isolation
- No credential leakage
- Secure temp file handling

## Constraints & Dependencies
**Technical Constraints**:
- Must work with pytest 7.x
- Must support Python 3.8+
- Must handle Windows/Mac/Linux
- Cannot break existing tests

**Timeline**: Required before new feature development

**Dependencies**:
- Pytest and plugins installed
- Current test suite passing

**Resource Constraints**: 6-8 hours implementation

## Current Infrastructure Issues

### Issue 1: Inconsistent Async Fixtures
```python
# BAD - Mixing async and sync incorrectly
@pytest.fixture
def async_client():  # Wrong - should be async
    return AsyncClient()

@pytest.fixture
async def context():  # Correct but inconsistent usage
    return PipelineContext()

# GOOD - Consistent async fixtures
@pytest.fixture
async def async_client():
    client = AsyncClient()
    yield client
    await client.close()  # Proper cleanup

@pytest.fixture
async def pipeline_context(artifact_manager):
    context = PipelineContext(
        task_id="test-task",
        artifact_manager=artifact_manager
    )
    yield context
    # Cleanup handled by artifact_manager fixture
```

### Issue 2: Resource Cleanup Warnings
```python
# BAD - No cleanup
@pytest.fixture
def temp_artifacts_dir(tmp_path):
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir()
    return artifacts_dir

# GOOD - Proper cleanup with timing
@pytest.fixture
async def temp_artifacts_dir(tmp_path):
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir()
    yield artifacts_dir
    
    # Give async operations time to complete
    await asyncio.sleep(0.1)
    
    # Force cleanup
    import gc
    gc.collect()
    
    # Remove directory with retry
    for attempt in range(3):
        try:
            shutil.rmtree(artifacts_dir, ignore_errors=True)
            break
        except Exception:
            if attempt < 2:
                await asyncio.sleep(0.5)
```

### Issue 3: Mock Configuration Problems
```python
# BAD - Incomplete mock
mock_context = Mock()
mock_context.save_artifact = Mock()  # Not async!

# GOOD - Proper async mock
mock_context = AsyncMock(spec=PipelineContext)
mock_context.save_artifact = AsyncMock(return_value=None)
mock_context.get_artifact = AsyncMock(return_value=None)
mock_context.task_id = "test-task-123"
```

## Required Implementation

### Step 1: Create Base Test Classes

Establish standard test base classes:

```python
# tests/utils/base_test_cases.py

import pytest
import asyncio
import tempfile
import shutil
from pathlib import Path
from typing import Optional, Dict, Any
from unittest.mock import AsyncMock, Mock

from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager

class BaseAsyncTest:
    """Base class for async tests with proper setup/teardown."""
    
    @pytest.fixture(autouse=True)
    async def setup_async_test(self):
        """Set up async test environment."""
        # Store original event loop policy
        self._original_policy = asyncio.get_event_loop_policy()
        
        # Create new event loop for test
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        
        yield
        
        # Clean up pending tasks
        pending = asyncio.all_tasks(self.loop)
        for task in pending:
            task.cancel()
        
        # Wait for cancellation
        if pending:
            self.loop.run_until_complete(
                asyncio.gather(*pending, return_exceptions=True)
            )
        
        # Close loop
        self.loop.close()
        
        # Restore original policy
        asyncio.set_event_loop_policy(self._original_policy)

class BasePipelineTest(BaseAsyncTest):
    """Base class for pipeline-related tests."""
    
    @pytest.fixture
    async def artifact_manager(self, tmp_path):
        """Create artifact manager with proper cleanup."""
        artifacts_dir = tmp_path / "artifacts"
        artifacts_dir.mkdir(exist_ok=True)
        
        manager = ArtifactManager(artifacts_dir)
        yield manager
        
        # Cleanup
        await asyncio.sleep(0.1)  # Let async operations complete
        import gc
        gc.collect()
    
    @pytest.fixture
    async def pipeline_context(self, artifact_manager):
        """Create pipeline context with standard setup."""
        context = PipelineContext(
            task_id="test-task-123",
            pipeline_id="test-pipeline",
            artifact_manager=artifact_manager
        )
        yield context
    
    @pytest.fixture
    def mock_pipeline_context(self):
        """Create properly configured mock context."""
        mock = AsyncMock(spec=PipelineContext)
        mock.task_id = "test-task-123"
        mock.pipeline_id = "test-pipeline"
        mock.get = Mock(return_value={})
        mock.set = Mock()
        mock.save_artifact = AsyncMock(return_value=None)
        mock.get_artifact = AsyncMock(return_value=None)
        mock.list_artifacts = AsyncMock(return_value=[])
        return mock
```

### Step 2: Standardize Fixture Patterns

Create consistent fixtures:

```python
# tests/conftest.py

import pytest
import asyncio
import json
from pathlib import Path
from typing import Dict, Any, List

# Import base classes
from tests.utils.base_test_cases import BaseAsyncTest, BasePipelineTest

# Configure pytest-asyncio
pytest_plugins = ['pytest_asyncio']

@pytest.fixture(scope="session")
def event_loop_policy():
    """Use consistent event loop policy."""
    return asyncio.get_event_loop_policy()

@pytest.fixture
async def clean_temp_dir(tmp_path):
    """Temporary directory with guaranteed cleanup."""
    yield tmp_path
    
    # Aggressive cleanup for CI environments
    await asyncio.sleep(0.1)
    
    # Try multiple times to clean up
    for attempt in range(5):
        try:
            if tmp_path.exists():
                shutil.rmtree(tmp_path, ignore_errors=True)
            break
        except Exception:
            if attempt < 4:
                await asyncio.sleep(0.5 * (attempt + 1))

@pytest.fixture
async def sample_agent_config():
    """Standard agent configuration for tests."""
    return {
        "questions": [
            "What is your name?",
            "What is your email?",
            "What is your favorite color?"
        ]
    }

@pytest.fixture
async def sample_conversation_state():
    """Standard conversation state for tests."""
    from src.plugins.core.agent.types import ConversationState
    
    return ConversationState(
        questions=["Q1", "Q2", "Q3"],
        dialogue=[{"question": "Q1", "answer": "A1"}],
        current_index=1,
        waiting_for_answer=True
    )

@pytest.fixture
def mock_plugin_factory():
    """Factory for creating mock plugins."""
    def create_mock_plugin(name: str, suspend_at: Optional[int] = None):
        from src.plugins.plugin_base import PluginBase
        
        mock = AsyncMock(spec=PluginBase)
        mock.name = name
        mock.step_name = name
        
        if suspend_at is not None:
            mock.run.side_effect = [
                PluginSuspendedException(
                    message=f"Suspended at call {suspend_at}",
                    suspend_info={"call": suspend_at}
                )
                if i == suspend_at else Mock()
                for i in range(10)
            ]
        
        return mock
    
    return create_mock_plugin

@pytest.fixture
async def checkpoint_factory(artifact_manager):
    """Factory for creating test checkpoints."""
    from src.core.checkpoint_manager import CheckpointManager
    from src.core.dag_state import DAGState
    
    manager = CheckpointManager(artifact_manager)
    
    async def create_checkpoint(
        task_id: str,
        suspended_steps: List[str],
        completed_steps: Optional[List[str]] = None
    ) -> str:
        dag_state = DAGState()
        
        # Mark completed steps
        for step in (completed_steps or []):
            dag_state.mark_completed(step)
        
        # Create checkpoint
        checkpoint_id = await manager.create_checkpoint(
            task_id=task_id,
            pipeline_id="test-pipeline",
            dag_state=dag_state,
            context=PipelineContext(task_id=task_id),
            suspended_at_steps=suspended_steps,
            suspend_data={
                step: {"reason": f"Suspended at {step}"}
                for step in suspended_steps
            },
            suspend_reasons={
                step: f"Test suspension at {step}"
                for step in suspended_steps
            }
        )
        
        return checkpoint_id
    
    return create_checkpoint
```

### Step 3: Create Test Utilities

Build reusable test helpers:

```python
# tests/utils/test_helpers.py

import asyncio
import json
from typing import Any, Dict, List, Optional, Callable
from unittest.mock import AsyncMock, Mock, patch
from contextlib import asynccontextmanager

class AsyncContextManager:
    """Helper for testing async context managers."""
    
    def __init__(self, return_value: Any = None):
        self.return_value = return_value
        self.entered = False
        self.exited = False
    
    async def __aenter__(self):
        self.entered = True
        return self.return_value
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        self.exited = True
        return False

def create_async_mock_with_spec(spec_class):
    """Create async mock with proper spec."""
    mock = AsyncMock(spec=spec_class)
    
    # Set up common async methods
    for attr_name in dir(spec_class):
        attr = getattr(spec_class, attr_name)
        if asyncio.iscoroutinefunction(attr):
            setattr(mock, attr_name, AsyncMock())
    
    return mock

async def wait_for_condition(
    condition: Callable[[], bool],
    timeout: float = 5.0,
    interval: float = 0.1
) -> bool:
    """Wait for a condition to become true."""
    start_time = asyncio.get_event_loop().time()
    
    while not condition():
        if asyncio.get_event_loop().time() - start_time > timeout:
            return False
        await asyncio.sleep(interval)
    
    return True

class TestDataBuilder:
    """Builder for creating test data consistently."""
    
    @staticmethod
    def pipeline_config(
        name: str = "test-pipeline",
        steps: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """Build pipeline configuration."""
        return {
            "name": name,
            "version": "1.0.0",
            "steps": steps or [
                {
                    "name": "step1",
                    "type": "simple_transform",
                    "config": {"operation": "uppercase"}
                }
            ]
        }
    
    @staticmethod
    def agent_dialogue(
        exchanges: int = 3
    ) -> List[Dict[str, str]]:
        """Build agent dialogue data."""
        return [
            {
                "question": f"Question {i+1}?",
                "answer": f"Answer {i+1}"
            }
            for i in range(exchanges)
        ]
    
    @staticmethod
    def checkpoint_data(
        task_id: str = "test-task",
        suspended_steps: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Build checkpoint data."""
        return {
            "version": "1.0",
            "task_id": task_id,
            "pipeline_id": "test-pipeline",
            "checkpoint_id": "test-checkpoint-123",
            "created_at": "2025-01-23T10:00:00Z",
            "suspended_steps": suspended_steps or ["agent"],
            "dag_state": {
                "completed_steps": [],
                "in_progress_steps": suspended_steps or ["agent"],
                "failed_steps": []
            }
        }

@asynccontextmanager
async def assert_async_raises(exception_class, match: Optional[str] = None):
    """Assert that async code raises specific exception."""
    try:
        yield
        raise AssertionError(f"Expected {exception_class.__name__} but nothing was raised")
    except exception_class as e:
        if match and match not in str(e):
            raise AssertionError(
                f"Expected exception message to contain '{match}' but got '{str(e)}'"
            )
        # Expected exception raised
    except Exception as e:
        raise AssertionError(
            f"Expected {exception_class.__name__} but got {type(e).__name__}: {e}"
        )

class MockFileSystem:
    """Mock file system for testing."""
    
    def __init__(self):
        self.files: Dict[str, str] = {}
        self.directories: set = {"/"}
    
    def write_file(self, path: str, content: str):
        """Write mock file."""
        self.files[path] = content
        self._ensure_parent_dirs(path)
    
    def read_file(self, path: str) -> Optional[str]:
        """Read mock file."""
        return self.files.get(path)
    
    def exists(self, path: str) -> bool:
        """Check if path exists."""
        return path in self.files or path in self.directories
    
    def _ensure_parent_dirs(self, path: str):
        """Ensure parent directories exist."""
        parts = path.split("/")[:-1]
        for i in range(1, len(parts) + 1):
            dir_path = "/".join(parts[:i])
            if dir_path:
                self.directories.add(dir_path)
```

### Step 4: Fix Common Test Patterns

Update existing tests to use proper patterns:

```python
# Example of fixing a test file

# BEFORE - Problematic test
class TestAgentPlugin:
    def test_suspend_resume(self):  # Not async!
        plugin = AgentPlugin()
        context = Mock()  # Wrong mock type
        
        # No cleanup
        result = plugin.run(inputs, context)
        
# AFTER - Fixed test
class TestAgentPlugin(BasePipelineTest):
    @pytest.mark.asyncio
    async def test_suspend_resume(
        self, 
        mock_pipeline_context,
        sample_agent_config,
        checkpoint_factory
    ):
        """Test agent suspend and resume with proper async handling."""
        # Use provided fixtures
        plugin = AgentPlugin(
            step_name="test-agent",
            config=sample_agent_config
        )
        
        # Proper async execution
        with pytest.raises(PluginSuspendedException) as exc_info:
            await plugin.run(
                AgentInput(),
                mock_pipeline_context
            )
        
        # Verify suspension
        assert "Agent question" in str(exc_info.value)
        
        # Verify artifact was saved
        mock_pipeline_context.save_artifact.assert_called_once()
        
        # No manual cleanup needed - handled by fixtures
```

### Step 5: Document Testing Patterns

Create testing guide:

```python
# tests/README.md

"""
# Testing Guide for Praxis

## Test Organization

tests/
├── unit/           # Fast, isolated unit tests
├── integration/    # Component integration tests
├── e2e/           # End-to-end scenario tests
├── utils/         # Shared test utilities
└── fixtures/      # Test data and configurations

## Writing Tests

### 1. Use Base Test Classes

```python
from tests.utils.base_test_cases import BasePipelineTest

class TestMyFeature(BasePipelineTest):
    # Inherits proper async setup and fixtures
```

### 2. Use Standard Fixtures

```python
@pytest.mark.asyncio
async def test_my_feature(
    pipeline_context,      # Real context with artifact manager
    mock_pipeline_context, # Mocked context for unit tests
    checkpoint_factory,    # Create test checkpoints
    sample_agent_config   # Standard test configs
):
    pass
```

### 3. Handle Async Properly

```python
# Always use pytest.mark.asyncio
@pytest.mark.asyncio
async def test_async_operation():
    result = await async_function()
    assert result == expected
    
# Use AsyncMock for async methods
mock = AsyncMock()
mock.async_method.return_value = "result"
```

### 4. Clean Resource Management

```python
# Use fixtures for resource management
@pytest.fixture
async def my_resource(clean_temp_dir):
    resource = await create_resource(clean_temp_dir)
    yield resource
    await resource.cleanup()  # Automatic cleanup
```

### 5. Test Data Patterns

```python
from tests.utils.test_helpers import TestDataBuilder

# Use builders for consistent test data
pipeline = TestDataBuilder.pipeline_config(
    name="test-pipeline",
    steps=[...]
)
```

## Common Patterns

### Testing Exceptions

```python
from tests.utils.test_helpers import assert_async_raises

async with assert_async_raises(ValueError, match="Invalid input"):
    await function_that_should_fail()
```

### Mocking Patterns

```python
# Mock async context managers
mock_cm = AsyncContextManager(return_value="data")
with patch("module.function", return_value=mock_cm):
    result = await code_using_context_manager()
```

### Waiting for Conditions

```python
from tests.utils.test_helpers import wait_for_condition

# Wait for async operation to complete
success = await wait_for_condition(
    lambda: task.done(),
    timeout=5.0
)
assert success, "Task did not complete"
```

## Running Tests

# All tests
pytest

# Specific category
pytest tests/unit/
pytest tests/integration/

# With coverage
pytest --cov=src --cov-report=html

# Parallel execution
pytest -n auto

# Verbose with stdout
pytest -vv -s

## Debugging Tests

# Run single test
pytest tests/unit/test_file.py::TestClass::test_method -vv -s

# Drop into debugger on failure
pytest --pdb

# Show local variables on failure
pytest -l
"""
```

## Testing & Validation Steps

### Infrastructure Validation
- [ ] All tests use consistent patterns
- [ ] No resource warnings in test output
- [ ] Async tests properly configured
- [ ] Mocks correctly specified
- [ ] Cleanup verified with monitoring

### Pattern Compliance
- [ ] Base classes used where appropriate
- [ ] Standard fixtures utilized
- [ ] Test data builders employed
- [ ] Error handling patterns followed

### CI/CD Verification
- [ ] Tests pass in fresh environment
- [ ] No flaky test failures
- [ ] Resource usage acceptable
- [ ] Parallel execution works

### Documentation Check
- [ ] Testing guide complete
- [ ] Examples provided
- [ ] Common issues documented
- [ ] Best practices clear

## Behavioral Contract
- Test infrastructure MUST be reliable
- Tests MUST run in isolation
- Resources MUST be cleaned up
- Patterns MUST be consistent
- Documentation MUST be current
- Tests MUST be maintainable

## Parent/Sub Tasks
- Parent Task: Code quality improvements
- Blocks: All new test development
- Related: CI/CD pipeline improvements

## Cross-Task Validation
- Must support all test types
- Must work with existing tests
- Should improve test reliability
- Must reduce test complexity

## Implementation Details

### Files to Create/Modify
```
tests/
├── conftest.py (MODIFY - standardize fixtures)
├── utils/
│   ├── base_test_cases.py (NEW)
│   ├── test_helpers.py (NEW)
│   └── __init__.py (NEW)
├── README.md (NEW - testing guide)
└── pytest.ini (MODIFY - configuration)

All test files:
- Update to use base classes
- Fix async patterns
- Use standard fixtures
```

### Pytest Configuration

```ini
# pytest.ini
[tool:pytest]
asyncio_mode = auto
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
addopts = 
    --strict-markers
    --tb=short
    --disable-warnings
    -p no:cacheprovider
markers =
    unit: Unit tests
    integration: Integration tests
    e2e: End-to-end tests
    slow: Slow tests
filterwarnings =
    ignore::DeprecationWarning
    ignore::ResourceWarning
```

## Risk Assessment
**Technical Risks**:
- Breaking existing tests during migration
- Performance impact from cleanup
- Complexity from abstractions

**Mitigation**:
- Gradual migration approach
- Performance monitoring
- Keep abstractions simple

## Notes
- Focus on developer experience
- Prioritize reliability over features
- Document patterns clearly
- Monitor test execution times
- Consider Windows compatibility

## Future Improvements
- Add test performance tracking
- Create test report dashboard
- Implement test fuzzing
- Add mutation testing
- Build test generator tools