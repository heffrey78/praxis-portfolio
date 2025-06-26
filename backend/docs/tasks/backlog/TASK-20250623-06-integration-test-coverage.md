# TASK-20250623-06 - Create Comprehensive Integration Tests
Status: BACKLOG
Priority: HIGH
Assignee: TBD
Created: 2025-06-23
Updated: 2025-06-23

## User Story
As a framework maintainer
I want comprehensive integration tests for suspend/resume functionality
So that I can confidently deploy changes without breaking production workflows

## Problem Statement
**Current Situation**: Integration test coverage is insufficient:
- Only basic unit tests exist for individual components
- No end-to-end suspend/resume cycle testing
- No tests for error recovery scenarios
- No tests for concurrent operations
- No performance regression tests
- Missing edge case coverage

**Desired Outcome**: Comprehensive test suite that validates all suspend/resume scenarios, catches regressions early, and provides confidence in the system's reliability.

**Impact of Not Solving**:
- Bugs slip into production
- Manual testing burden increases
- Fear of making changes
- Customer-discovered bugs
- Lengthy debugging sessions
- Reputation damage from failures

## User Context
**Primary User Persona**:
- Role: QA Engineer/Developer
- Technical Level: Advanced Python testing
- Use Frequency: Every code change
- Key Pain Points: Uncertain about coverage, manual testing burden

**Secondary Users**:
- CI/CD pipeline consumers
- Release managers needing confidence
- Developers needing fast feedback
- Support engineers reproducing issues

## Business Requirements
**Strategic Alignment**: Quality is essential for enterprise adoption

**Success Metrics**:
- Quantitative: 90%+ code coverage for suspend/resume paths
- Quantitative: All critical paths have integration tests
- Quantitative: <10 minute test execution time
- Qualitative: Developers confident in making changes

**ROI Justification**:
- 80% reduction in production bugs
- 60% faster development cycles
- 90% reduction in manual testing
- 50% less time debugging issues

## Functional Requirements
**Core Functionality**:
1. Test complete suspend/resume cycles
2. Test error scenarios and recovery
3. Test concurrent operations
4. Test performance characteristics
5. Test all input methods (CLI, API, MCP)
6. Test edge cases and limits

**Testing Journey**:
- Entry Point: Developer pushes code
- Key Actions: Tests run automatically
- Exit Point: Clear pass/fail with diagnostics

## Technical Context
**Integration Points**:
- Full pipeline execution stack
- Checkpoint persistence layer
- Task management system
- CLI commands
- Artifact storage
- Plugin framework

**Data Requirements**:
- Test fixtures for various scenarios
- Mock data for external systems
- Performance baseline data
- Expected output validation

**Performance Expectations**:
- Individual tests <30 seconds
- Full suite <10 minutes
- Parallel execution support
- Minimal resource usage

**Security Requirements**:
- Test permission boundaries
- Validate data isolation
- Check for information leaks

## Constraints & Dependencies
**Technical Constraints**:
- Must work in CI/CD environment
- Cannot require external services
- Must be deterministic
- Must handle async operations

**Timeline**: Required before production release

**Dependencies**:
- All suspend/resume features implemented
- Test infrastructure working
- Mock systems available

**Resource Constraints**: 8-12 hours implementation

## Current Test Gaps

### Gap 1: No End-to-End Tests
```python
# MISSING - Full cycle test
async def test_complete_suspend_resume_cycle():
    """Test entire suspend/resume lifecycle."""
    # Create pipeline with agent plugin
    # Execute until suspension
    # Verify checkpoint created
    # Resume with data
    # Verify completion
    pass
```

### Gap 2: No Concurrent Operation Tests
```python
# MISSING - Concurrency test
async def test_concurrent_resume_prevention():
    """Test that concurrent resumes are prevented."""
    # Start first resume
    # Attempt second resume
    # Verify second is rejected
    pass
```

### Gap 3: No Error Recovery Tests
```python
# MISSING - Error recovery
async def test_resume_with_artifact_failure():
    """Test resume when artifact system fails."""
    # Create suspended pipeline
    # Simulate artifact failure
    # Attempt resume
    # Verify graceful handling
    pass
```

## Required Implementation

### Step 1: Create Test Framework

Set up integration test infrastructure:

```python
# tests/integration/test_suspend_resume_integration.py

import pytest
import asyncio
import json
from pathlib import Path
from typing import Dict, Any, Optional
from unittest.mock import AsyncMock, patch

from src.core.pipeline_executor import PipelineExecutor
from src.core.checkpoint_manager import CheckpointManager
from src.core.context import PipelineContext
from src.cli.commands.pipeline import resume
from src.plugins.core.agent.plugin import AgentPlugin

class SuspendResumeTestFramework:
    """Framework for suspend/resume integration tests."""
    
    def __init__(self, temp_dir: Path):
        self.temp_dir = temp_dir
        self.artifact_dir = temp_dir / "artifacts"
        self.artifact_dir.mkdir(exist_ok=True)
        
        # Initialize components
        self.artifact_manager = ArtifactManager(self.artifact_dir)
        self.checkpoint_manager = CheckpointManager(self.artifact_manager)
        self.task_manager = TaskManager()
        self.dag_executor = DAGExecutor(
            checkpoint_manager=self.checkpoint_manager,
            task_manager=self.task_manager
        )
        self.pipeline_executor = PipelineExecutor(
            dag_executor=self.dag_executor
        )
    
    async def create_test_pipeline(
        self, 
        name: str, 
        steps: List[Dict[str, Any]]
    ) -> PipelineConfig:
        """Create a test pipeline configuration."""
        return PipelineConfig(
            name=name,
            version="1.0.0",
            steps=steps
        )
    
    async def execute_until_suspend(
        self, 
        pipeline: PipelineConfig,
        params: Optional[Dict[str, Any]] = None
    ) -> Tuple[str, str]:
        """Execute pipeline until it suspends."""
        task_id = str(uuid.uuid4())
        context = PipelineContext(
            task_id=task_id,
            pipeline_id=pipeline.name,
            params=params or {}
        )
        
        try:
            await self.pipeline_executor.execute(
                pipeline_config=pipeline,
                context=context
            )
        except PipelineSuspendedException as e:
            return task_id, e.checkpoint_id
        
        raise AssertionError("Pipeline did not suspend")
    
    async def resume_pipeline(
        self,
        task_id: str,
        checkpoint_id: str,
        resume_data: Dict[str, Any]
    ) -> PipelineResult:
        """Resume a suspended pipeline."""
        context = PipelineContext(
            task_id=task_id,
            __resume_data__=resume_data,
            __checkpoint_id__=checkpoint_id
        )
        
        checkpoint = self.checkpoint_manager.load_checkpoint(
            task_id, 
            checkpoint_id
        )
        pipeline = await self.load_pipeline(checkpoint.pipeline_name)
        
        return await self.pipeline_executor.resume_pipeline(
            pipeline_config=pipeline,
            context=context,
            checkpoint=checkpoint
        )

@pytest.fixture
async def test_framework(tmp_path):
    """Create test framework instance."""
    return SuspendResumeTestFramework(tmp_path)
```

### Step 2: Implement Core Integration Tests

Create comprehensive test scenarios:

```python
@pytest.mark.integration
class TestSuspendResumeIntegration:
    """Integration tests for suspend/resume functionality."""
    
    @pytest.mark.asyncio
    async def test_simple_suspend_resume_cycle(self, test_framework):
        """Test basic suspend and resume flow."""
        # Create pipeline with agent step
        pipeline = await test_framework.create_test_pipeline(
            name="test_simple_suspend",
            steps=[
                {
                    "name": "collect_name",
                    "type": "agent",
                    "config": {
                        "questions": ["What is your name?"]
                    }
                }
            ]
        )
        
        # Execute until suspend
        task_id, checkpoint_id = await test_framework.execute_until_suspend(
            pipeline
        )
        
        # Verify suspension state
        checkpoint = test_framework.checkpoint_manager.load_checkpoint(
            task_id, checkpoint_id
        )
        assert checkpoint is not None
        assert checkpoint.suspended_steps == ["collect_name"]
        assert "What is your name?" in checkpoint.suspend_reasons["collect_name"]
        
        # Resume with answer
        result = await test_framework.resume_pipeline(
            task_id=task_id,
            checkpoint_id=checkpoint_id,
            resume_data={
                "collect_name": {"answer": "Alice"}
            }
        )
        
        # Verify completion
        assert result.status == "completed"
        
        # Verify output
        dialogue = await test_framework.artifact_manager.get_artifact(
            task_id, "collect_name/dialogue.json"
        )
        dialogue_data = json.loads(dialogue)
        assert dialogue_data == [
            {"question": "What is your name?", "answer": "Alice"}
        ]
    
    @pytest.mark.asyncio
    async def test_multi_step_suspend_resume(self, test_framework):
        """Test pipeline with multiple suspend points."""
        pipeline = await test_framework.create_test_pipeline(
            name="test_multi_suspend",
            steps=[
                {
                    "name": "collect_name",
                    "type": "agent",
                    "config": {
                        "questions": ["What is your name?"]
                    }
                },
                {
                    "name": "collect_email",
                    "type": "agent", 
                    "config": {
                        "questions": ["What is your email?"]
                    },
                    "depends_on": ["collect_name"]
                }
            ]
        )
        
        # First suspension
        task_id, checkpoint_id1 = await test_framework.execute_until_suspend(
            pipeline
        )
        
        # Resume first step
        try:
            await test_framework.resume_pipeline(
                task_id=task_id,
                checkpoint_id=checkpoint_id1,
                resume_data={
                    "collect_name": {"answer": "Bob"}
                }
            )
        except PipelineSuspendedException as e:
            checkpoint_id2 = e.checkpoint_id
        else:
            pytest.fail("Expected second suspension")
        
        # Verify second suspension
        checkpoint2 = test_framework.checkpoint_manager.load_checkpoint(
            task_id, checkpoint_id2
        )
        assert checkpoint2.suspended_steps == ["collect_email"]
        
        # Resume second step
        result = await test_framework.resume_pipeline(
            task_id=task_id,
            checkpoint_id=checkpoint_id2,
            resume_data={
                "collect_email": {"answer": "bob@example.com"}
            }
        )
        
        assert result.status == "completed"
    
    @pytest.mark.asyncio
    async def test_parallel_step_suspension(self, test_framework):
        """Test suspension with parallel steps."""
        pipeline = await test_framework.create_test_pipeline(
            name="test_parallel_suspend",
            steps=[
                {
                    "name": "agent1",
                    "type": "agent",
                    "config": {"questions": ["Question 1?"]}
                },
                {
                    "name": "agent2",
                    "type": "agent",
                    "config": {"questions": ["Question 2?"]}
                }
            ]
        )
        
        # Execute until both suspend
        task_id, checkpoint_id = await test_framework.execute_until_suspend(
            pipeline
        )
        
        # Verify both steps suspended
        checkpoint = test_framework.checkpoint_manager.load_checkpoint(
            task_id, checkpoint_id
        )
        assert set(checkpoint.suspended_steps) == {"agent1", "agent2"}
        
        # Resume both with data
        result = await test_framework.resume_pipeline(
            task_id=task_id,
            checkpoint_id=checkpoint_id,
            resume_data={
                "agent1": {"answer": "Answer 1"},
                "agent2": {"answer": "Answer 2"}
            }
        )
        
        assert result.status == "completed"
    
    @pytest.mark.asyncio
    async def test_loop_suspend_resume(self, test_framework):
        """Test suspension within a loop."""
        pipeline = await test_framework.create_test_pipeline(
            name="test_loop_suspend",
            steps=[
                {
                    "name": "loop_questions",
                    "type": "loop",
                    "config": {
                        "items": ["Name", "Age", "City"],
                        "var": "question_type"
                    },
                    "steps": [
                        {
                            "name": "ask_question",
                            "type": "agent",
                            "config": {
                                "questions": ["What is your {question_type}?"]
                            }
                        }
                    ]
                }
            ]
        )
        
        # Track suspensions and resumes
        suspensions = []
        
        task_id = None
        checkpoint_id = None
        
        # Execute through loop
        for i, question_type in enumerate(["Name", "Age", "City"]):
            if i == 0:
                # Initial execution
                task_id, checkpoint_id = await test_framework.execute_until_suspend(
                    pipeline
                )
            else:
                # Resume from previous
                try:
                    await test_framework.resume_pipeline(
                        task_id=task_id,
                        checkpoint_id=checkpoint_id,
                        resume_data={
                            "ask_question": {"answer": f"My {question_type}"}
                        }
                    )
                except PipelineSuspendedException as e:
                    checkpoint_id = e.checkpoint_id
            
            suspensions.append(checkpoint_id)
        
        # Final resume
        result = await test_framework.resume_pipeline(
            task_id=task_id,
            checkpoint_id=checkpoint_id,
            resume_data={
                "ask_question": {"answer": "My City"}
            }
        )
        
        assert result.status == "completed"
        assert len(suspensions) == 3
```

### Step 3: Error Scenario Tests

Test error handling and recovery:

```python
@pytest.mark.integration
class TestSuspendResumeErrors:
    """Test error scenarios in suspend/resume."""
    
    @pytest.mark.asyncio
    async def test_resume_without_required_data(self, test_framework):
        """Test resume with missing required data."""
        # Create and suspend pipeline
        pipeline = await test_framework.create_test_pipeline(
            name="test_missing_data",
            steps=[{"name": "agent", "type": "agent", "config": {"questions": ["Name?"]}}]
        )
        
        task_id, checkpoint_id = await test_framework.execute_until_suspend(pipeline)
        
        # Try to resume without data
        with pytest.raises(ValueError, match="Missing resume data"):
            await test_framework.resume_pipeline(
                task_id=task_id,
                checkpoint_id=checkpoint_id,
                resume_data={}  # Missing required data
            )
    
    @pytest.mark.asyncio
    async def test_concurrent_resume_prevention(self, test_framework):
        """Test that concurrent resumes are prevented."""
        # Create and suspend pipeline
        pipeline = await test_framework.create_test_pipeline(
            name="test_concurrent",
            steps=[{"name": "agent", "type": "agent", "config": {"questions": ["Name?"]}}]
        )
        
        task_id, checkpoint_id = await test_framework.execute_until_suspend(pipeline)
        
        # Start first resume
        resume_task1 = asyncio.create_task(
            test_framework.resume_pipeline(
                task_id=task_id,
                checkpoint_id=checkpoint_id,
                resume_data={"agent": {"answer": "Alice"}}
            )
        )
        
        # Small delay to ensure first resume starts
        await asyncio.sleep(0.1)
        
        # Try second resume
        with pytest.raises(RuntimeError, match="already in progress"):
            await test_framework.resume_pipeline(
                task_id=task_id,
                checkpoint_id=checkpoint_id,
                resume_data={"agent": {"answer": "Bob"}}
            )
        
        # Let first resume complete
        result = await resume_task1
        assert result.status == "completed"
    
    @pytest.mark.asyncio
    async def test_artifact_failure_during_suspend(self, test_framework):
        """Test handling of artifact save failure during suspension."""
        pipeline = await test_framework.create_test_pipeline(
            name="test_artifact_failure",
            steps=[{"name": "agent", "type": "agent", "config": {"questions": ["Name?"]}}]
        )
        
        # Mock artifact save to fail
        with patch.object(
            test_framework.artifact_manager, 
            'save_artifact',
            side_effect=IOError("Disk full")
        ):
            with pytest.raises(IOError):
                await test_framework.execute_until_suspend(pipeline)
        
        # Verify no partial state
        checkpoints = test_framework.checkpoint_manager.list_checkpoints()
        assert len(checkpoints) == 0
    
    @pytest.mark.asyncio 
    async def test_resume_after_definition_change(self, test_framework):
        """Test resume when pipeline definition changed."""
        # Original pipeline
        pipeline_v1 = await test_framework.create_test_pipeline(
            name="test_definition_change",
            steps=[
                {"name": "step1", "type": "agent", "config": {"questions": ["Q1?"]}},
                {"name": "step2", "type": "agent", "config": {"questions": ["Q2?"]}}
            ]
        )
        
        # Execute and suspend
        task_id, checkpoint_id = await test_framework.execute_until_suspend(
            pipeline_v1
        )
        
        # Modify pipeline (remove step2)
        pipeline_v2 = await test_framework.create_test_pipeline(
            name="test_definition_change",
            steps=[
                {"name": "step1", "type": "agent", "config": {"questions": ["Q1?"]}}
            ]
        )
        
        # Override pipeline loading to return v2
        with patch.object(
            test_framework, 
            'load_pipeline',
            return_value=pipeline_v2
        ):
            # Resume should handle gracefully
            result = await test_framework.resume_pipeline(
                task_id=task_id,
                checkpoint_id=checkpoint_id,
                resume_data={"step1": {"answer": "A1"}}
            )
            
            assert result.status == "completed"
```

### Step 4: Performance Tests

Add performance regression tests:

```python
@pytest.mark.integration
class TestSuspendResumePerformance:
    """Performance tests for suspend/resume."""
    
    @pytest.mark.asyncio
    @pytest.mark.timeout(30)  # 30 second timeout
    async def test_large_context_suspend_resume(self, test_framework):
        """Test suspend/resume with large context data."""
        # Create large context data (1MB)
        large_data = "x" * (1024 * 1024)
        
        pipeline = await test_framework.create_test_pipeline(
            name="test_large_context",
            steps=[
                {
                    "name": "process_data",
                    "type": "agent",
                    "config": {"questions": ["Process?"]}
                }
            ]
        )
        
        # Execute with large context
        start_time = time.time()
        task_id, checkpoint_id = await test_framework.execute_until_suspend(
            pipeline,
            params={"large_data": large_data}
        )
        suspend_time = time.time() - start_time
        
        # Verify checkpoint created quickly
        assert suspend_time < 5.0  # Should complete within 5 seconds
        
        # Resume
        start_time = time.time()
        result = await test_framework.resume_pipeline(
            task_id=task_id,
            checkpoint_id=checkpoint_id,
            resume_data={"process_data": {"answer": "Yes"}}
        )
        resume_time = time.time() - start_time
        
        assert resume_time < 5.0
        assert result.status == "completed"
    
    @pytest.mark.asyncio
    async def test_many_step_performance(self, test_framework):
        """Test performance with many steps."""
        # Create pipeline with 50 steps
        steps = [
            {
                "name": f"step_{i}",
                "type": "simple_transform",
                "config": {"operation": "uppercase"}
            }
            for i in range(50)
        ]
        
        # Add one suspend step
        steps.append({
            "name": "confirm",
            "type": "agent",
            "config": {"questions": ["Continue?"]}
        })
        
        pipeline = await test_framework.create_test_pipeline(
            name="test_many_steps",
            steps=steps
        )
        
        # Execute and measure
        start_time = time.time()
        task_id, checkpoint_id = await test_framework.execute_until_suspend(
            pipeline,
            params={"input": "test"}
        )
        
        # Should handle many steps efficiently
        assert time.time() - start_time < 10.0
        
        # Verify only suspended step needs processing on resume
        start_time = time.time()
        result = await test_framework.resume_pipeline(
            task_id=task_id,
            checkpoint_id=checkpoint_id,
            resume_data={"confirm": {"answer": "Yes"}}
        )
        
        # Resume should be fast (skip completed steps)
        assert time.time() - start_time < 2.0
        assert result.status == "completed"
```

### Step 5: CLI Integration Tests

Test CLI commands:

```python
@pytest.mark.integration
class TestCLISuspendResume:
    """Test CLI integration for suspend/resume."""
    
    def test_list_suspended_command(self, runner, test_framework):
        """Test listing suspended pipelines."""
        # Create some suspended pipelines
        # ... setup code ...
        
        result = runner.invoke(app, ["pipeline", "list-suspended"])
        assert result.exit_code == 0
        assert "Suspended Pipelines" in result.output
    
    def test_resume_command_interactive(self, runner, test_framework, monkeypatch):
        """Test interactive resume command."""
        # Mock user input
        user_inputs = ["John Doe", "john@example.com"]
        monkeypatch.setattr('builtins.input', lambda _: user_inputs.pop(0))
        
        result = runner.invoke(
            app, 
            ["pipeline", "resume", "task123", "--interactive"]
        )
        
        assert result.exit_code == 0
        assert "Pipeline completed successfully" in result.output
```

## Testing & Validation Steps

### Test Organization
- [ ] Create clear test categories (unit, integration, e2e)
- [ ] Use consistent naming conventions
- [ ] Group related tests in classes
- [ ] Use descriptive test names

### Test Coverage Goals
- [ ] 90%+ coverage for suspend/resume code paths
- [ ] All error scenarios covered
- [ ] All CLI commands tested
- [ ] Performance baselines established

### CI/CD Integration
- [ ] Tests run on every PR
- [ ] Parallel test execution
- [ ] Test results visible in PR
- [ ] Coverage reports generated

### Manual Verification
- [ ] Run full test suite locally
- [ ] Verify test output clarity
- [ ] Check test execution time
- [ ] Validate coverage reports

## Behavioral Contract
- Tests MUST be deterministic
- Tests MUST clean up resources
- Tests MUST provide clear failure messages
- Tests MUST run in isolation
- Tests MUST complete within timeout
- Tests MUST work in CI environment

## Parent/Sub Tasks
- Parent Task: Suspend/Resume Feature
- Depends on: All implementation tasks
- Blocks: Production release
- Related: Test infrastructure improvements

## Cross-Task Validation
- Must test all implemented features
- Must work with test infrastructure
- Should use common test utilities
- Must validate against requirements

## Implementation Details

### Files to Create/Modify
```
tests/integration/
├── test_suspend_resume_integration.py (NEW)
├── test_suspend_resume_errors.py (NEW)
├── test_suspend_resume_performance.py (NEW)
├── test_cli_suspend_resume.py (NEW)
└── conftest.py (MODIFY - add fixtures)

tests/fixtures/
├── pipelines/ (NEW - test pipeline definitions)
└── data/ (NEW - test data files)

tests/utils/
└── suspend_resume_helpers.py (NEW - test utilities)
```

### Test Execution Strategy
```bash
# Run all suspend/resume tests
pytest tests/ -k "suspend_resume" -v

# Run with coverage
pytest tests/integration/test_suspend_resume*.py --cov=src.core --cov-report=html

# Run performance tests only
pytest tests/integration/test_suspend_resume_performance.py -v

# Run in parallel
pytest tests/integration/ -n auto
```

## Risk Assessment
**Technical Risks**:
- Flaky tests due to timing issues
- Resource cleanup failures
- CI environment differences

**Mitigation**:
- Use proper async patterns
- Implement robust cleanup
- Test in CI-like environment locally

## Notes
- Focus on real-world scenarios
- Keep tests maintainable
- Document complex test setups
- Consider test data management
- Plan for test evolution

## Future Improvements
- Add fuzzing tests for edge cases
- Create visual test reports
- Add contract testing
- Implement chaos testing
- Build test scenario generator