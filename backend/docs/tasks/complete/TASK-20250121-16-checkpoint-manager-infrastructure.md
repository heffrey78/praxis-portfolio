# TASK-20250121-16 - Checkpoint Manager Infrastructure
Status: ACTIVE
Priority: HIGH
Assignee: Claude
Created: 2025-01-21
Updated: 2025-01-21

## User Story
As a pipeline developer
I want to save and restore pipeline execution state
So that pipelines can be suspended and resumed with full context preservation

## Acceptance Criteria
- [ ] Create CheckpointManager class that handles state persistence
- [ ] Support serialization of DAGState, PipelineContext, and step outputs
- [ ] Handle large object serialization (>1MB) with separate storage
- [ ] Support atomic checkpoint creation with retry logic
- [ ] Implement checkpoint metadata tracking and expiration
- [ ] Add "suspended" state to TaskManager and StepStatus enum
- [ ] Support concurrent resume protection (first resume wins)
- [ ] Handle non-serializable objects gracefully (providers, connections)
- [ ] Create comprehensive test suite with 90%+ coverage

## Gherkin Scenarios
```gherkin
Feature: Pipeline Checkpoint Management

Scenario: Create checkpoint during execution
  Given a pipeline is running with completed steps
  When a step requests suspension
  Then a checkpoint is created with current state
  And the checkpoint includes all context data
  And large objects are stored separately
  And the task status changes to "suspended"

Scenario: Resume from checkpoint
  Given a valid checkpoint exists
  When resume is requested with the checkpoint ID
  Then the DAG state is restored
  And the context data is restored
  And completed steps are not re-executed
  And execution continues from suspension point

Scenario: Handle concurrent resume attempts
  Given a checkpoint is being resumed
  When another resume attempt is made
  Then the second attempt is rejected
  And an appropriate error message is returned

Scenario: Checkpoint expiration
  Given a checkpoint older than 7 days
  When loading checkpoints
  Then the expired checkpoint is marked as expired
  And it cannot be used for resume
```

## Testing & Validation Steps

### Unit Tests
- [ ] Checkpoint creation with various data types
- [ ] Large object handling (JSON and pickle fallback)
- [ ] Checkpoint loading and validation
- [ ] Concurrent resume protection
- [ ] Expiration handling
- [ ] Retry logic for transient failures

### Integration Tests
- [ ] Full pipeline checkpoint/resume cycle
- [ ] Integration with TaskManager state updates
- [ ] Integration with DAGExecutor
- [ ] Artifact manager integration

### Manual Testing Checklist
- [ ] Create checkpoint with complex pipeline state
- [ ] Verify checkpoint files are created correctly
- [ ] Test resume with missing checkpoint
- [ ] Test concurrent resume attempts
- [ ] Verify large context objects are handled
- [ ] Test checkpoint cleanup

## Behavioral Contract

### CheckpointManager Interface
```python
class CheckpointManager:
    def __init__(self, artifact_manager: ArtifactManager):
        """Initialize with artifact manager for storage."""
        
    def create_checkpoint(
        self,
        task_id: str,
        pipeline_id: str,
        dag_state: DAGState,
        context: PipelineContext,
        suspended_at_steps: List[str],
        suspend_data: Dict[str, Dict[str, Any]],
        suspend_reasons: Dict[str, str],
        expires_in_hours: int = 168,
        retry_count: int = 3
    ) -> str:
        """Create checkpoint with retry logic."""
        
    def load_checkpoint(
        self, 
        task_id: str, 
        checkpoint_id: Optional[str] = None
    ) -> Optional[PipelineCheckpoint]:
        """Load checkpoint by ID or latest for task."""
        
    def start_resume(self, checkpoint_id: str) -> bool:
        """Mark checkpoint as resuming, return False if already resuming."""
        
    def complete_resume(self, checkpoint_id: str):
        """Mark resume as complete."""
```

### State Serialization Requirements
1. **DAGState serialization**:
   - Convert sets to lists for JSON
   - Track suspended steps separately
   - Preserve step timing and outputs

2. **Context serialization**:
   - Handle basic types directly
   - Large objects (>1MB) stored separately
   - Non-JSON types pickled with base64
   - Provider config saved (not actual provider)

3. **Checkpoint format**:
   - JSON-based for human readability
   - Versioned for future compatibility
   - Includes metadata for validation

## Parent/Sub Tasks
- Parent Task: None (foundational infrastructure)
- Sub Tasks: 
  - TASK-20250121-17-dag-executor-suspend-resume
  - TASK-20250121-18-agent-plugin

## Cross-Task Validation
- CheckpointManager must integrate with:
  - DAGExecutor for state capture
  - TaskManager for status updates
  - ArtifactManager for storage
  - MCP tools for external access
- Checkpoint format must support all plugin types
- Must handle pipeline definition changes between suspend/resume

## Implementation Details

### File Structure
```
src/
├── core/
│   ├── checkpoint_manager.py (NEW)
│   └── suspend_context.py (NEW)
├── models/
│   └── checkpoint.py (NEW)
└── core/
    ├── dag_state.py (MODIFY - add serialization)
    ├── context.py (MODIFY - add serialization support)
    └── task_manager.py (MODIFY - add suspended state)
```

### Checkpoint Storage
```
artifacts/<task_id>/
├── checkpoints/
│   ├── <checkpoint_id>.json
│   ├── large_objects/
│   │   └── <checkpoint_id>_<key>.json/.pkl
│   └── metadata.json
```

### Key Design Decisions
1. Use artifact manager for storage (consistent with existing patterns)
2. JSON primary format with pickle fallback
3. Atomic operations with file locking
4. Checkpoint IDs are UUIDs for uniqueness
5. In-memory lock for resume coordination

## Notes
- Start with synchronous checkpoint creation
- Consider async optimization in future iteration
- Provider objects cannot be serialized - only config
- Loop state preservation is critical for complex pipelines
- Consider compression for large checkpoints in v2