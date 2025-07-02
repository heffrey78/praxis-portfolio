# TASK-20250623-04 - Add Comprehensive Error Handling to Agent Plugin
Status: BACKLOG
Priority: HIGH
Assignee: TBD
Created: 2025-06-23
Updated: 2025-06-23

## User Story
As a pipeline operator
I want clear error messages and graceful failure handling
So that I can diagnose and recover from issues without data loss

## Problem Statement
**Current Situation**: The agent plugin has minimal error handling:
- Silent failures when artifact operations fail
- No validation of resume data structure
- Generic exception catching that hides root causes
- No cleanup on failure
- Missing error context for debugging
- No distinction between recoverable and fatal errors

**Desired Outcome**: Robust error handling that provides clear diagnostics, preserves data integrity, and enables graceful recovery.

**Impact of Not Solving**:
- Data loss when artifacts fail to save
- Cryptic errors that are hard to debug
- Pipeline crashes instead of graceful degradation
- Users unable to diagnose issues
- Support burden increases dramatically
- Silent corruption of conversation state

## User Context
**Primary User Persona**:
- Role: DevOps Engineer running pipelines
- Technical Level: Intermediate
- Use Frequency: Daily operations
- Key Pain Points: Vague errors, lost work, inability to recover from failures

**Secondary Users**:
- Developers debugging plugin issues
- Support engineers helping users
- System administrators monitoring pipeline health
- End users affected by pipeline failures

## Business Requirements
**Strategic Alignment**: Reliability is key to enterprise adoption

**Success Metrics**:
- Quantitative: 90% of errors provide actionable messages
- Quantitative: Zero data loss from artifact failures
- Quantitative: 50% reduction in support tickets
- Qualitative: Users can self-diagnose common issues

**ROI Justification**:
- Reduced support costs
- Improved system reliability
- Faster issue resolution
- Better user satisfaction

## Functional Requirements
**Core Functionality**:
1. Validate all inputs and configuration
2. Handle artifact operation failures gracefully
3. Provide detailed error context
4. Implement retry logic for transient failures
5. Ensure data consistency on errors
6. Log errors with appropriate severity

**Error Recovery Journey**:
- Entry Point: Operation fails
- Key Actions: Log context, attempt recovery, preserve state
- Exit Point: Clear error message with recovery steps

## Technical Context
**Integration Points**:
- PipelineContext error handling
- Artifact storage systems
- Logging infrastructure
- Checkpoint/resume mechanism

**Data Requirements**:
- Error context (operation, input data, state)
- Stack traces for debugging
- Correlation IDs for tracing
- Timestamp and environment info

**Performance Expectations**: 
- Error handling adds <5ms overhead
- Retry logic has exponential backoff
- Timeouts prevent hanging

**Security Requirements**:
- Never log sensitive data
- Sanitize error messages for external display
- Prevent error-based information disclosure

## Constraints & Dependencies
**Technical Constraints**:
- Must work within async/await patterns
- Cannot break existing error contracts
- Must handle both sync and async errors

**Timeline**: Critical for production readiness

**Dependencies**:
- Logging infrastructure must be available
- TASK-20250623-01 (async fixes) must be complete

**Resource Constraints**: 4-6 hours implementation time

## Current Error Handling Gaps

### Gap 1: Silent Artifact Failures
```python
# BAD - Silent failure
try:
    state_artifact = await context.get_artifact(...)
    if state_artifact:
        state_data = json.loads(state_artifact)
        return ConversationState.from_dict(state_data)
except Exception:
    pass  # Silent failure!
return ConversationState(questions=config.questions)

# GOOD - Proper error handling
try:
    state_artifact = await context.get_artifact(...)
    if state_artifact:
        state_data = json.loads(state_artifact)
        return ConversationState.from_dict(state_data)
except json.JSONDecodeError as e:
    logger.warning(
        f"Corrupted conversation state for {self.step_name}: {e}. "
        "Starting fresh conversation."
    )
except Exception as e:
    logger.error(
        f"Failed to load conversation state for {self.step_name}: {e}",
        exc_info=True
    )
return ConversationState(questions=config.questions)
```

### Gap 2: No Input Validation
```python
# BAD - No validation
answer = step_resume_data.get("answer")
if answer is not None:
    conversation_state.add_answer(answer)

# GOOD - Validate input
answer = step_resume_data.get("answer")
if not isinstance(answer, str):
    raise ValueError(
        f"Invalid answer type: expected str, got {type(answer).__name__}"
    )
if len(answer) > 10000:  # Reasonable limit
    raise ValueError(
        f"Answer too long: {len(answer)} characters (max 10000)"
    )
conversation_state.add_answer(answer)
```

### Gap 3: No Retry Logic
```python
# BAD - Single attempt
await context.save_artifact(path, content)

# GOOD - Retry with backoff
async def save_with_retry(context, path, content, max_retries=3):
    for attempt in range(max_retries):
        try:
            await context.save_artifact(path, content)
            return
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            wait_time = 2 ** attempt  # Exponential backoff
            logger.warning(
                f"Artifact save failed (attempt {attempt + 1}/{max_retries}): {e}. "
                f"Retrying in {wait_time}s..."
            )
            await asyncio.sleep(wait_time)
```

## Required Implementation

### Step 1: Create Error Types

Define specific exception classes:

```python
# In src/plugins/core/agent/errors.py (NEW FILE)

class AgentPluginError(Exception):
    """Base exception for agent plugin errors."""
    pass

class ConversationStateError(AgentPluginError):
    """Error related to conversation state management."""
    pass

class InvalidResumeDataError(AgentPluginError):
    """Invalid resume data provided."""
    pass

class ArtifactOperationError(AgentPluginError):
    """Failed artifact operation."""
    pass

class ConfigurationError(AgentPluginError):
    """Invalid plugin configuration."""
    pass
```

### Step 2: Add Input Validation

Create validation functions:

```python
def validate_resume_data(data: Dict[str, Any], schema: Dict[str, Any]) -> None:
    """Validate resume data against expected schema."""
    if not isinstance(data, dict):
        raise InvalidResumeDataError(
            f"Resume data must be a dictionary, got {type(data).__name__}"
        )
    
    # Check required fields
    required = schema.get("required", [])
    missing = set(required) - set(data.keys())
    if missing:
        raise InvalidResumeDataError(
            f"Missing required fields: {', '.join(missing)}"
        )
    
    # Validate answer field
    if "answer" in data:
        answer = data["answer"]
        if not isinstance(answer, str):
            raise InvalidResumeDataError(
                f"Answer must be a string, got {type(answer).__name__}"
            )
        if len(answer) > 10000:
            raise InvalidResumeDataError(
                f"Answer too long: {len(answer)} characters (max 10000)"
            )

def validate_config(config: Union[Dict[str, Any], AgentConfig]) -> AgentConfig:
    """Validate and normalize configuration."""
    try:
        if isinstance(config, dict):
            return AgentConfig(**config)
        elif isinstance(config, AgentConfig):
            return config
        else:
            raise ConfigurationError(
                f"Invalid config type: {type(config).__name__}"
            )
    except ValidationError as e:
        raise ConfigurationError(f"Invalid configuration: {e}")
```

### Step 3: Implement Retry Logic

Add retry decorator:

```python
import asyncio
from functools import wraps
from typing import TypeVar, Callable

T = TypeVar('T')

def async_retry(max_attempts: int = 3, backoff_factor: float = 2.0):
    """Decorator for async functions with retry logic."""
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> T:
            last_exception = None
            
            for attempt in range(max_attempts):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt == max_attempts - 1:
                        logger.error(
                            f"{func.__name__} failed after {max_attempts} attempts",
                            exc_info=True
                        )
                        raise
                    
                    wait_time = backoff_factor ** attempt
                    logger.warning(
                        f"{func.__name__} failed (attempt {attempt + 1}/{max_attempts}): {e}. "
                        f"Retrying in {wait_time}s..."
                    )
                    await asyncio.sleep(wait_time)
            
            raise last_exception
        return wrapper
    return decorator
```

### Step 4: Update Agent Plugin

Implement comprehensive error handling:

```python
class AgentPlugin(PluginBase):
    def __init__(self, **kwargs):
        self.step_name = kwargs.pop('step_name', 'agent')
        super().__init__(**kwargs)
        
        # Validate configuration early
        try:
            self.config = validate_config(self.config)
        except ConfigurationError as e:
            logger.error(f"Invalid agent configuration: {e}")
            raise

    async def run(self, inputs: AgentInput, context: PipelineContext) -> AgentOutput:
        """Execute agent dialogue with comprehensive error handling."""
        try:
            # Load conversation state with error handling
            conversation_state = await self._load_state_safe(context)
            
            # Handle resume data with validation
            resume_data = context.get("__resume_data__", {})
            step_resume_data = resume_data.get(self.step_name, {})
            
            if step_resume_data and conversation_state.waiting_for_answer:
                try:
                    validate_resume_data(
                        step_resume_data, 
                        {"required": ["answer"], "properties": {"answer": {"type": "string"}}}
                    )
                    answer = step_resume_data["answer"]
                    conversation_state.add_answer(answer)
                except InvalidResumeDataError as e:
                    logger.error(f"Invalid resume data: {e}")
                    raise
            
            # Check if more questions to ask
            if conversation_state.has_more_questions():
                question = conversation_state.get_next_question()
                
                # Save state with retry
                await self._save_state_safe(context, conversation_state)
                
                # Suspend for user input
                raise PluginSuspendedException(
                    message=f"Agent question: {question}",
                    suspend_info={
                        "question": question,
                        "question_index": conversation_state.current_index - 1,
                        "checkpoint_data": conversation_state.to_dict()
                    },
                    resume_schema={
                        "type": "object",
                        "properties": {
                            "answer": {
                                "type": "string",
                                "description": "User's answer to the question",
                                "maxLength": 10000
                            }
                        },
                        "required": ["answer"]
                    }
                )
            
            # All questions answered, save dialogue
            dialogue_artifact = conversation_state.to_dialogue()
            await self._save_dialogue_safe(context, dialogue_artifact)
            
            return AgentOutput(
                dialogue=dialogue_artifact,
                completed=True
            )
            
        except PluginSuspendedException:
            # Re-raise suspension requests
            raise
        except (InvalidResumeDataError, ConfigurationError):
            # Re-raise validation errors with context
            raise
        except Exception as e:
            # Log unexpected errors with full context
            logger.error(
                f"Unexpected error in agent plugin {self.step_name}",
                extra={
                    "step_name": self.step_name,
                    "task_id": getattr(context, 'task_id', 'unknown'),
                    "error_type": type(e).__name__
                },
                exc_info=True
            )
            raise AgentPluginError(f"Agent execution failed: {e}") from e

    @async_retry(max_attempts=3)
    async def _save_state_safe(
        self, 
        context: PipelineContext, 
        state: ConversationState
    ) -> None:
        """Save state with retry logic."""
        try:
            state_data = state.to_dict()
            await context.save_artifact(
                f"{self.step_name}/conversation_state.json",
                json.dumps(state_data, indent=2)
            )
            logger.debug(f"Saved conversation state for {self.step_name}")
        except Exception as e:
            raise ArtifactOperationError(
                f"Failed to save conversation state: {e}"
            ) from e

    async def _load_state_safe(self, context: PipelineContext) -> ConversationState:
        """Load state with comprehensive error handling."""
        config = self.config
        
        try:
            state_content = await context.get_artifact(
                f"{self.step_name}/conversation_state.json"
            )
            
            if state_content:
                try:
                    state_data = json.loads(state_content)
                    state = ConversationState.from_dict(state_data)
                    logger.debug(f"Loaded conversation state for {self.step_name}")
                    return state
                except json.JSONDecodeError as e:
                    logger.warning(
                        f"Corrupted conversation state for {self.step_name}: {e}. "
                        "Starting fresh conversation.",
                        extra={"state_content_preview": state_content[:100]}
                    )
                except Exception as e:
                    logger.warning(
                        f"Invalid conversation state structure for {self.step_name}: {e}. "
                        "Starting fresh conversation."
                    )
        except Exception as e:
            logger.info(
                f"No existing conversation state for {self.step_name}: {e}. "
                "Starting fresh conversation."
            )
        
        # Return fresh state if loading fails
        return ConversationState(questions=config.questions)

    @async_retry(max_attempts=3)
    async def _save_dialogue_safe(
        self, 
        context: PipelineContext, 
        dialogue: List[Dict[str, str]]
    ) -> None:
        """Save dialogue with retry logic."""
        try:
            await context.save_artifact(
                f"{self.step_name}/dialogue.json",
                json.dumps(dialogue, indent=2)
            )
            logger.info(
                f"Successfully saved dialogue for {self.step_name} "
                f"with {len(dialogue)} entries"
            )
        except Exception as e:
            raise ArtifactOperationError(
                f"Failed to save dialogue artifact: {e}"
            ) from e
```

### Step 5: Add Logging Configuration

Ensure proper logging setup:

```python
import logging
import sys

# Configure logger for the plugin
logger = logging.getLogger(__name__)

# Ensure we have a handler if running standalone
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
    )
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
```

## Testing & Validation Steps

### Unit Tests for Error Cases
- [ ] Test validation of invalid resume data
- [ ] Test handling of corrupted state files
- [ ] Test retry logic with simulated failures
- [ ] Test error message content and clarity
- [ ] Test logging output for debugging

### Integration Tests
- [ ] Test full error recovery flow
- [ ] Test partial failure scenarios
- [ ] Test concurrent error conditions
- [ ] Verify no data loss on errors

### Error Injection Testing
```python
@pytest.mark.asyncio
async def test_artifact_save_failure(agent_plugin, mock_context):
    """Test handling of artifact save failures."""
    # Simulate failure
    mock_context.save_artifact.side_effect = IOError("Disk full")
    
    with pytest.raises(ArtifactOperationError) as exc_info:
        await agent_plugin._save_state_safe(mock_context, state)
    
    assert "Failed to save conversation state" in str(exc_info.value)
    assert mock_context.save_artifact.call_count == 3  # Retried

@pytest.mark.asyncio
async def test_invalid_resume_data(agent_plugin, mock_context):
    """Test validation of resume data."""
    mock_context.get.return_value = {
        "__resume_data__": {
            "agent": {"answer": 12345}  # Invalid type
        }
    }
    
    with pytest.raises(InvalidResumeDataError) as exc_info:
        await agent_plugin.run(inputs, mock_context)
    
    assert "Answer must be a string" in str(exc_info.value)
```

### Manual Testing Checklist
- [ ] Simulate disk full during artifact save
- [ ] Provide invalid JSON for state loading
- [ ] Submit non-string answer in resume data
- [ ] Test with extremely long answers
- [ ] Verify error messages are helpful

## Behavioral Contract
- All errors MUST provide actionable messages
- Transient failures MUST be retried
- Data integrity MUST be preserved on errors
- Sensitive information MUST NOT appear in logs
- Error context MUST include debugging information
- Fatal vs recoverable errors MUST be distinguished

## Parent/Sub Tasks
- Parent Task: Production readiness
- Depends on: TASK-20250623-01 (async fixes)
- Related: Logging infrastructure tasks
- Blocks: Production deployment

## Cross-Task Validation
- Error handling must work with async patterns
- Must integrate with framework's error handling
- Should follow logging standards
- Must preserve checkpoint consistency

## Implementation Details

### Files to Modify
```
src/plugins/core/agent/
├── plugin.py (MODIFY - add error handling)
├── errors.py (NEW - custom exceptions)
├── validators.py (NEW - validation functions)
└── __init__.py (MODIFY - export errors)

tests/unit/plugins/
└── test_agent_errors.py (NEW - error case tests)
```

### Error Handling Patterns

Follow these patterns from the codebase:

```python
# Specific exceptions for different failure modes
class SpecificError(BaseError):
    """Detailed docstring explaining when this occurs."""
    pass

# Rich error context
raise SpecificError(
    f"Operation failed: {details}",
    extra_context={
        "step": self.step_name,
        "task_id": context.task_id,
        "timestamp": datetime.now().isoformat()
    }
)

# Graceful degradation
try:
    result = await risky_operation()
except NonCriticalError as e:
    logger.warning(f"Using fallback: {e}")
    result = get_fallback_value()
```

## Risk Assessment
**Technical Risks**:
- Over-aggressive retry might mask real issues
- Too many error types might complicate handling
- Performance impact from validation

**Mitigation**:
- Set reasonable retry limits
- Keep error hierarchy simple
- Profile validation performance

## Error Message Guidelines

Good error messages should:
1. **State what happened**: "Failed to save conversation state"
2. **Explain why**: "Artifact storage returned 403 Forbidden"
3. **Suggest action**: "Check storage permissions for task artifacts"
4. **Provide context**: Include step name, task ID, timestamp

Example format:
```
Failed to save conversation state for step 'customer_survey': 
Artifact storage returned 403 Forbidden.
Check storage permissions for task ID 'abc-123' at path 'customer_survey/conversation_state.json'.
This is attempt 3 of 3. The operation will not be retried.
```

## Notes
- Error handling is critical for production reliability
- Good errors save hours of debugging time
- Consider structured logging for machine parsing
- Document common errors in user guide
- Monitor error rates in production

## Future Enhancements
- Add circuit breaker for repeated failures
- Implement error recovery strategies
- Add telemetry for error tracking
- Create error dashboard for monitoring
- Add self-healing capabilities