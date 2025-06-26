# TASK-20250126-04 - Add Comprehensive Test Coverage for Suspend/Resume
Status: BACKLOG
Priority: HIGH
Assignee: Unassigned
Created: 2025-01-26
Updated: 2025-01-26

## User Story
As a pipeline developer
I want comprehensive test coverage for the suspend/resume functionality
So that I can confidently make changes without breaking this critical feature

## Acceptance Criteria
- Test coverage for suspend/resume code >= 90%
- Unit tests for all suspend/resume components
- Integration tests for complete suspend/resume flows
- E2E tests for interactive agent scenarios
- Performance tests for checkpoint operations
- Error scenario tests with recovery validation
- Tests pass in CI/CD pipeline

## Gherkin Scenarios
```gherkin
Feature: Pipeline Suspend and Resume

Scenario: Interactive agent suspension and successful resume
  Given a pipeline with an interactive agent step
  When the agent step requests suspension
  Then a checkpoint is created with correct suspend data
  And the pipeline state is SUSPENDED
  When the pipeline resumes with user data
  Then the checkpoint is loaded correctly
  And execution continues from the suspended step
  And artifacts are saved properly

Scenario: ExecutionContext provider methods during resume
  Given a resumed pipeline with ExecutionContext
  When a plugin calls context.get_provider()
  Then the provider is returned correctly
  And context.save_artifact() works properly
  And all delegated methods function correctly

Scenario: Multiple suspension cycles
  Given a pipeline that suspends multiple times
  When each suspension occurs
  Then separate checkpoints are created
  And each resume loads the correct checkpoint
  And state is maintained across cycles
```

## Testing & Validation Steps

### Unit Test Structure
```
tests/unit/
├── test_execution_context_complete.py
├── test_suspend_resume_state.py
├── test_checkpoint_suspend_data.py
└── test_agent_artifact_manager.py
```

### Critical Unit Tests

#### 1. ExecutionContext Provider Support
```python
# test_execution_context_complete.py
import pytest
from unittest.mock import Mock, AsyncMock

class TestExecutionContextProviderSupport:
    def test_provider_methods_available(self):
        """Test all provider methods are accessible."""
        pipeline_ctx = Mock(spec=PipelineContext)
        exec_ctx = ExecutionContext(
            pipeline_context=pipeline_ctx,
            task_id="test-123",
            resume_data={"step": "data"},
            is_resumed=True
        )
        
        # Set provider on wrapped context
        provider = Mock()
        pipeline_ctx.get_provider.return_value = provider
        
        # Verify delegation works
        assert exec_ctx.get_provider() == provider
        assert exec_ctx.has_provider is True
        
    async def test_save_artifact_delegation(self):
        """Test artifact saving is properly delegated."""
        pipeline_ctx = Mock(spec=PipelineContext)
        pipeline_ctx.save_artifact = AsyncMock(return_value="path/to/artifact")
        
        exec_ctx = ExecutionContext(pipeline_ctx, "test-123")
        
        path = await exec_ctx.save_artifact("test.txt", "content")
        assert path == "path/to/artifact"
        pipeline_ctx.save_artifact.assert_called_once_with(
            "test.txt", "content", subdir=None
        )
```

#### 2. Suspend/Resume State Management
```python
# test_suspend_resume_state.py
class TestSuspendResumeState:
    async def test_checkpoint_with_suspend_info(self):
        """Test checkpoint creation with suspension info."""
        checkpoint_manager = CheckpointManager(artifact_manager)
        
        # Create checkpoint with suspend data
        checkpoint_id = await checkpoint_manager.create_checkpoint(
            task_id="test-123",
            context=context,
            dag_state=dag_state,
            suspended_steps=["agent_step"],
            suspend_data={
                "agent_step": {
                    "executor_id": "exec-456",
                    "use_unified_executor": True,
                    "session_id": "session-789"
                }
            }
        )
        
        # Load and verify
        checkpoint = await checkpoint_manager.load_checkpoint(
            "test-123", checkpoint_id
        )
        assert checkpoint.suspend_data["agent_step"]["executor_id"] == "exec-456"
        
    async def test_resume_data_propagation(self):
        """Test resume data flows correctly through the system."""
        orchestrator = PipelineOrchestrator(container)
        
        # Create mock checkpoint
        checkpoint = PipelineCheckpoint(
            checkpoint_id="chk-123",
            task_id="task-123",
            pipeline_id="test-pipeline",
            suspend_data={"step": {"data": "value"}}
        )
        
        resume_data = {"user_input": "test message"}
        
        # Resume should create ExecutionContext with data
        with patch('src.core.orchestrator.create_execution_context') as mock_create:
            await orchestrator.resume_from_checkpoint(checkpoint, resume_data)
            
            mock_create.assert_called_with(
                task_id="task-123",
                container=ANY,
                resume_data=resume_data,
                is_resumed=True,
                checkpoint_id="chk-123"
            )
```

#### 3. Agent Artifact Saving Tests
```python
# test_agent_artifact_manager.py
class TestAgentArtifactSaving:
    async def test_interactive_session_artifacts(self):
        """Test artifacts are saved after interactive session."""
        executor = InteractivePipelineExecutor(container)
        
        # Mock conversation data
        conversation_history = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there!"}
        ]
        collected_data = {"name": "Test User"}
        
        # Test artifact saving
        await executor._save_agent_artifacts(
            context=Mock(),
            task_id="test-123",
            step_name="agent",
            conversation_history=conversation_history,
            collected_data=collected_data
        )
        
        # Verify files created
        expected_files = [
            "artifacts/test-123/agent/agent_transcript.txt",
            "artifacts/test-123/agent/conversation_history.json",
            "artifacts/test-123/agent/collected_data.json"
        ]
        for file_path in expected_files:
            assert Path(file_path).exists()
```

### Integration Tests

#### 1. Full Suspend/Resume Cycle
```python
# tests/integration/test_suspend_resume_cycle.py
async def test_complete_suspend_resume_cycle():
    """Test entire suspend/resume flow."""
    container = DependencyContainer()
    
    # Create pipeline with agent step
    pipeline = PipelineDefinition(
        id="test-suspend",
        steps=[
            StepConfig(
                name="agent",
                plugin="agent",
                config={"mode": "interactive"}
            ),
            StepConfig(
                name="summarize",
                plugin="content_summarize",
                depends_on=["agent"]
            )
        ]
    )
    
    # Execute until suspension
    orchestrator = container.get_orchestrator()
    context = create_execution_context(task_id="test-123", container=container)
    
    with pytest.raises(PipelineSuspendedException) as exc_info:
        await orchestrator.run_pipeline("test-suspend", context)
    
    # Verify suspension state
    assert exc_info.value.suspended_steps == ["agent"]
    checkpoint_id = exc_info.value.checkpoint_id
    
    # Simulate user interaction and resume
    resume_data = {
        "agent": {
            "complete": True,
            "conversation_history": [...],
            "collected_data": {...}
        }
    }
    
    # Load checkpoint and resume
    checkpoint = await container.get_checkpoint_manager().load_checkpoint(
        "test-123", checkpoint_id
    )
    await orchestrator.resume_from_checkpoint(checkpoint, resume_data)
    
    # Verify pipeline completed
    task = container.get_task_manager().get_task_details("test-123")
    assert task["status"] == "completed"
    
    # Verify artifacts saved
    artifacts = await container.get_artifact_manager().list_artifacts(
        "test-123", "agent"
    )
    assert "agent_transcript.txt" in artifacts
```

#### 2. Error Recovery Tests
```python
async def test_checkpoint_corruption_recovery():
    """Test recovery from corrupted checkpoint."""
    # Create corrupted checkpoint file
    checkpoint_path = Path("artifacts/test-123/.checkpoints/bad.json")
    checkpoint_path.write_text("{ invalid json")
    
    # Attempt to load
    checkpoint_manager = CheckpointManager(artifact_manager)
    
    # Should handle gracefully
    with pytest.raises(CheckpointError) as exc_info:
        await checkpoint_manager.load_checkpoint("test-123", "bad")
    
    assert "corrupted" in str(exc_info.value).lower()
```

### E2E Tests

#### Interactive Agent E2E Test
```python
# tests/e2e/test_interactive_agent_e2e.py
async def test_interactive_agent_full_flow():
    """Test complete interactive agent flow with real components."""
    # This test simulates actual user interaction
    
    # Start pipeline
    process = await asyncio.create_subprocess_exec(
        "pdm", "run", "praxis", "pipeline", "run", "interactive-agent-test",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    
    # Wait for suspension prompt
    output = await process.stdout.read(1024)
    assert b"Interactive session started" in output
    
    # Send user input
    process.stdin.write(b"Hello, I need help\n")
    await process.stdin.drain()
    
    # Wait for agent response
    output = await process.stdout.read(1024)
    assert b"How can I help you" in output
    
    # Exit session
    process.stdin.write(b"/exit\n")
    await process.stdin.drain()
    
    # Wait for completion
    await process.wait()
    assert process.returncode == 0
    
    # Verify artifacts
    task_id = extract_task_id_from_output(output)
    artifacts = list(Path(f"artifacts/{task_id}/agent").glob("*"))
    assert len(artifacts) >= 2  # transcript and history
```

### Performance Tests
```python
# tests/performance/test_checkpoint_performance.py
async def test_checkpoint_creation_performance():
    """Test checkpoint creation stays under 100ms."""
    checkpoint_manager = CheckpointManager(artifact_manager)
    
    # Create large context
    large_context = create_large_context(mb_size=10)
    
    start_time = time.time()
    await checkpoint_manager.create_checkpoint(
        task_id="perf-test",
        context=large_context,
        dag_state=dag_state
    )
    duration = time.time() - start_time
    
    assert duration < 0.1, f"Checkpoint creation took {duration}s"

async def test_concurrent_checkpoint_access():
    """Test concurrent checkpoint operations don't deadlock."""
    checkpoint_manager = CheckpointManager(artifact_manager)
    
    async def create_and_load(task_id):
        checkpoint_id = await checkpoint_manager.create_checkpoint(...)
        await checkpoint_manager.load_checkpoint(task_id, checkpoint_id)
    
    # Run 10 concurrent operations
    tasks = [create_and_load(f"task-{i}") for i in range(10)]
    
    # Should complete within 5 seconds
    await asyncio.wait_for(
        asyncio.gather(*tasks),
        timeout=5.0
    )
```

## Test Data Fixtures
```python
# tests/fixtures/suspend_resume_fixtures.py
@pytest.fixture
def mock_execution_context():
    """Create mock ExecutionContext with all required attributes."""
    pipeline_ctx = Mock(spec=PipelineContext)
    exec_ctx = ExecutionContext(
        pipeline_context=pipeline_ctx,
        task_id="test-123",
        resume_data={"test": "data"},
        is_resumed=True,
        checkpoint_id="chk-456"
    )
    # Set up provider
    exec_ctx._provider = Mock()
    exec_ctx._model = "gpt-4"
    return exec_ctx

@pytest.fixture
async def suspended_checkpoint(tmp_path):
    """Create a checkpoint in suspended state."""
    checkpoint = PipelineCheckpoint(
        checkpoint_id="test-chk",
        task_id="test-task",
        pipeline_id="test-pipeline",
        created_at=datetime.now(timezone.utc),
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        dag_state_path=str(tmp_path / "dag.json"),
        context_path=str(tmp_path / "context.json"),
        suspend_data={
            "agent": {
                "executor_id": "exec-123",
                "use_unified_executor": True
            }
        }
    )
    return checkpoint
```

## Coverage Requirements
- Overall suspend/resume code: >= 90%
- Critical paths (checkpoint save/load): >= 95%
- Error handling paths: >= 85%
- Integration scenarios: 100% of defined cases

## Parent/Sub Tasks
- Parent Task: None
- Sub Tasks:
  - Set up test infrastructure
  - Write unit tests
  - Write integration tests
  - Write E2E tests
  - Add performance benchmarks
- Dependencies: 
  - TASK-20250126-01 (ExecutionContext fixes)
  - TASK-20250126-02 (Artifact manager)

## Cross-Task Validation
- Tests must work with refactored ExecutionContext
- Tests must verify new artifact manager usage
- Performance tests establish baselines
- Error tests verify recovery mechanisms

## CI/CD Integration
```yaml
# .github/workflows/suspend-resume-tests.yml
name: Suspend/Resume Tests
on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Install dependencies
        run: pdm install
      - name: Run suspend/resume tests
        run: |
          pdm run pytest tests/unit/test_*suspend*.py -v
          pdm run pytest tests/integration/test_*suspend*.py -v
          pdm run pytest tests/e2e/test_interactive_agent_e2e.py -v
      - name: Check coverage
        run: |
          pdm run pytest --cov=src.core.execution_context \
                        --cov=src.core.checkpoint_manager \
                        --cov=src.cli.interactive_pipeline_executor \
                        --cov-fail-under=90
```

## Definition of Done
- [ ] All test files created and passing
- [ ] Coverage targets met (>= 90%)
- [ ] Tests run in CI/CD pipeline
- [ ] Performance benchmarks established
- [ ] Error scenarios thoroughly tested
- [ ] Integration with other tasks validated
- [ ] Documentation updated with test guide
- [ ] Test reliability verified (no flaky tests)