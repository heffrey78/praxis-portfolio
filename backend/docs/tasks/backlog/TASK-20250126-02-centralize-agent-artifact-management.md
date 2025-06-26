# TASK-20250126-02 - Centralize Agent Artifact Management
Status: BACKLOG
Priority: HIGH
Assignee: Unassigned
Created: 2025-01-26
Updated: 2025-01-26

## User Story
As a pipeline developer
I want a single, centralized service for managing agent artifacts
So that artifact saving logic isn't duplicated across multiple layers and execution modes

## Acceptance Criteria
- Single `AgentArtifactManager` service handles all agent artifact operations
- No duplicate artifact saving code in plugin vs CLI layers
- Works consistently across single-turn and interactive modes
- Supports all artifact types: transcript, conversation history, collected data
- Provides async and sync interfaces for compatibility
- Properly handles errors without failing pipelines
- Maintains backward compatibility with existing artifact structure

## Gherkin Scenarios
```gherkin
Feature: Centralized Agent Artifact Management

Scenario: Single-turn agent execution saves artifacts
  Given an agent plugin running in single-turn mode
  When the agent completes execution
  Then AgentArtifactManager saves the transcript
  And conversation history is saved as JSON
  And collected data is saved if present

Scenario: Interactive agent session saves artifacts
  Given an interactive agent session
  When the user exits or pipeline resumes
  Then AgentArtifactManager saves all conversation data
  And the same artifact structure is used as single-turn mode

Scenario: Artifact saving failure doesn't break pipeline
  Given an agent execution with artifact saving
  When artifact saving fails due to disk error
  Then the error is logged
  And the pipeline continues execution
  And the agent output is still returned
```

## Testing & Validation Steps

### Unit Tests Required
```python
# test_agent_artifact_manager.py
class TestAgentArtifactManager:
    async def test_save_conversation_artifacts(self):
        """Test saving all artifact types."""
        manager = AgentArtifactManager(artifact_manager)
        
        conversation_data = ConversationData(
            transcript="User: Hello\nAgent: Hi",
            history=[
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": "Hi"}
            ],
            collected_data={"name": "John", "email": "john@example.com"}
        )
        
        artifacts = await manager.save_conversation_artifacts(
            task_id="test-123",
            step_name="agent",
            conversation_data=conversation_data
        )
        
        assert artifacts['transcript_path'] == "artifacts/test-123/agent/agent_transcript.txt"
        assert artifacts['history_path'] == "artifacts/test-123/agent/conversation_history.json"
        assert artifacts['data_path'] == "artifacts/test-123/agent/collected_data.json"
    
    async def test_error_handling(self):
        """Test graceful error handling."""
        manager = AgentArtifactManager(MockFailingArtifactManager())
        
        # Should not raise even if underlying manager fails
        artifacts = await manager.save_conversation_artifacts(...)
        assert artifacts == {}  # Empty dict on failure
    
    def test_transcript_formatting(self):
        """Test conversation formatting."""
        transcript = manager.format_transcript(history)
        assert "User:" in transcript
        assert "Assistant:" in transcript
        assert transcript.count("\n\n") == len(history) - 1
```

### Integration Tests
```python
async def test_plugin_integration():
    """Test integration with agent plugin."""
    # Run agent plugin
    output = await agent_plugin.run(context)
    
    # Verify artifacts were saved via manager
    artifacts = await artifact_manager.list_artifacts(task_id, "agent")
    assert "agent_transcript.txt" in artifacts
    assert "conversation_history.json" in artifacts

async def test_interactive_integration():
    """Test integration with interactive executor."""
    # Run interactive pipeline
    executor = InteractivePipelineExecutor(container)
    success, _ = await executor.execute(pipeline, params)
    
    # Verify same artifacts saved
    artifacts = await artifact_manager.list_artifacts(task_id, "agent")
    assert "agent_transcript.txt" in artifacts
```

### Manual Testing Checklist
- [ ] Run single-turn agent pipeline, verify artifacts
- [ ] Run interactive agent pipeline, verify artifacts
- [ ] Simulate disk full error, verify graceful handling
- [ ] Test with large conversations (1000+ messages)
- [ ] Verify artifact permissions and ownership

## Behavioral Contract

### AgentArtifactManager Interface
```python
class AgentArtifactManager:
    """Centralized manager for agent-related artifacts."""
    
    def __init__(self, artifact_manager: ArtifactManager):
        """Initialize with underlying artifact manager."""
        
    async def save_conversation_artifacts(
        self,
        task_id: str,
        step_name: str,
        conversation_data: ConversationData,
        context: Optional[ExecutionContext] = None
    ) -> Dict[str, str]:
        """
        Save all conversation artifacts.
        
        Args:
            task_id: Pipeline task ID
            step_name: Agent step name
            conversation_data: Conversation data to save
            context: Optional execution context for direct saving
            
        Returns:
            Dict mapping artifact type to saved path
            Empty dict if saving fails
        """
    
    def format_transcript(
        self, 
        history: List[Dict[str, str]]
    ) -> str:
        """Format conversation history as human-readable transcript."""
    
    async def save_transcript(
        self,
        task_id: str,
        step_name: str,
        transcript: str,
        context: Optional[ExecutionContext] = None
    ) -> Optional[str]:
        """Save conversation transcript."""
    
    async def save_conversation_history(
        self,
        task_id: str,
        step_name: str,
        history: List[Dict[str, str]],
        context: Optional[ExecutionContext] = None
    ) -> Optional[str]:
        """Save conversation history as JSON."""
    
    async def save_collected_data(
        self,
        task_id: str,
        step_name: str,
        data: Dict[str, Any],
        context: Optional[ExecutionContext] = None
    ) -> Optional[str]:
        """Save collected data as JSON."""
```

### ConversationData Model
```python
@dataclass
class ConversationData:
    """Container for all conversation-related data."""
    transcript: str
    history: List[Dict[str, str]]
    collected_data: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None
```

### Integration Points
- Used by: AgentPlugin, InteractivePipelineExecutor
- Uses: ArtifactManager (for actual file operations)
- Must support: Both ExecutionContext and direct ArtifactManager usage

### Invariants
- Artifact paths MUST follow pattern: `{task_id}/agent/{filename}`
- JSON files MUST be pretty-printed with 2-space indent
- Transcripts MUST use consistent "Role: content" format
- Errors MUST be logged but not propagated
- All operations MUST be async-first with sync wrappers

## Implementation Details

### File Structure
```
src/services/
└── agent_artifact_manager.py    # New service

src/plugins/core/agent/
└── plugin.py                    # Update to use manager

src/cli/
└── interactive_pipeline_executor.py  # Update to use manager
```

### Implementation Steps
1. Create `AgentArtifactManager` service with full implementation
2. Update `AgentPlugin` to use manager instead of direct saving
3. Update `InteractivePipelineExecutor` to use manager
4. Remove `_save_agent_artifacts` method from executor
5. Add manager to dependency container

### Error Handling Pattern
```python
async def save_conversation_artifacts(self, ...) -> Dict[str, str]:
    """Save artifacts with comprehensive error handling."""
    results = {}
    
    try:
        # Format transcript
        if conversation_data.transcript:
            transcript_path = await self._save_with_retry(
                self.save_transcript,
                task_id, step_name, conversation_data.transcript, context
            )
            if transcript_path:
                results['transcript_path'] = transcript_path
                
    except Exception as e:
        logger.error(f"Failed to save transcript: {e}", exc_info=True)
    
    # Continue with other artifacts even if one fails
    # ...
    
    return results

async def _save_with_retry(self, save_func, *args, **kwargs):
    """Retry logic for resilient saving."""
    for attempt in range(3):
        try:
            return await save_func(*args, **kwargs)
        except Exception as e:
            if attempt == 2:
                logger.error(f"Failed after 3 attempts: {e}")
                return None
            await asyncio.sleep(0.1 * (attempt + 1))
```

## Parent/Sub Tasks
- Parent Task: None
- Sub Tasks:
  - Update AgentPlugin to use manager
  - Update InteractivePipelineExecutor to use manager
  - Add manager to dependency injection
- Dependencies: TASK-20250126-01 (for proper ExecutionContext)

## Cross-Task Validation
- Interfaces exposed: AgentArtifactManager service
- Integration: All agent execution paths must use this
- Shared conventions: Artifact path structure
- Compatibility: Must maintain existing paths
- Breaking changes: None (additive only)

## Migration Guide
1. Add AgentArtifactManager to imports
2. Inject via dependency container
3. Replace direct artifact saving with manager calls
4. Remove duplicate formatting code
5. Update tests to verify manager usage

## Definition of Done
- [ ] AgentArtifactManager service implemented
- [ ] All artifact saving uses the manager
- [ ] No duplicate artifact code remains
- [ ] Unit tests pass with 95%+ coverage
- [ ] Integration tests verify both modes
- [ ] Error scenarios tested and handled
- [ ] Documentation updated
- [ ] Performance benchmarked (< 10ms overhead)