# Suspend/Resume Implementation Plan for Praxis (v2)

## Executive Summary

This document provides a comprehensive implementation plan for adding suspend and resume functionality to Praxis's pipeline execution system. Inspired by Mastra's workflow suspension model, this enhancement will enable Praxis to pause pipeline execution at any point and resume later with additional data, supporting interactive workflows, human-in-the-loop processes, and event-driven pipelines.

## 1. Current Understanding of the Problem

### 1.1 Current System Limitations

The current Praxis execution model has the following limitations:

1. **No Pause Capability**: Once started, pipelines run to completion or failure
2. **No Human Interaction**: Cannot pause for human input or approval
3. **No Event Waiting**: Cannot wait for external events or webhooks
4. **Limited Long-Running Support**: No ability to checkpoint progress for recovery
5. **No Partial Execution**: Cannot resume from a specific step after interruption

### 1.2 Comparison with Mastra's Approach

Mastra's suspend/resume system offers:

1. **Step-Level Suspension**: Individual steps can suspend execution
2. **Typed Suspend/Resume Data**: Schema-driven suspend and resume payloads
3. **Persistent State**: Full execution context preserved across suspensions
4. **Flexible Resume API**: Resume with additional data at suspended points
5. **Status Tracking**: Clear workflow states (running, suspended, success, failed)

### 1.3 Key Requirements for Praxis

1. **Graceful Degradation**: Plugins without suspend support continue to work
2. **State Persistence**: Reliable storage of execution state
3. **Type Safety**: Pydantic models for suspend/resume data validation
4. **CLI Integration**: Commands for suspending, resuming, and managing suspended tasks

## 2. Key Design Decisions

### 2.1 Pipeline Suspendability
- **All pipelines are suspendable** - No need to mark specific pipelines as suspendable
- Any plugin can suspend execution at any time


### 2.2 Resume Handling
- **First resume wins** - First resume attempt is handled, subsequent attempts are ignored while pipeline is running
- No locking mechanism for checkpoint access (simplifies implementation)
- No concurrent checkpoint write handling needed

### 2.3 Multi-Step Suspension
- When multiple steps suspend simultaneously, all must provide resume data
- Pipeline resumes only when all suspended steps have resume data
- Suspended steps tracked in checkpoint state

### 2.4 State Serialization
- Support for large object serialization using chunking if needed
- Provider state (OpenAI/Anthropic clients) not serialized - recreated on resume
- **Loop state preservation** - Current iteration index preserved in checkpoint for proper loop resumption

### 2.5 Error Recovery
- Suspension failures trigger automatic retry with exponential backoff
- Failed checkpoint writes logged but don't fail pipeline execution
- Checkpoint creation errors are non-fatal

## 3. Complete List of Files Involved

### 3.1 Core Files to Modify

| File Path | Description | Required Changes |
|-----------|-------------|------------------|
| `/src/core/dag_executor.py` | Main execution engine | Add checkpoint creation, suspension logic, resume capability |
| `/src/core/dag_state.py` | Execution state tracking | Add serialization methods, suspended state, loop state tracking |
| `/src/core/context.py` | Pipeline context | Add state serialization, checkpoint support, loop state preservation |
| `/src/core/task_manager.py` | Task persistence | Add checkpoint management methods |
| `/src/core/orchestrator.py` | Pipeline orchestration | Add resume orchestration logic |
| `/src/plugins/plugin_base.py` | Base plugin class | Add optional suspend/resume interface |
| `/src/core/step_config.py` | Step configuration | Add suspend/resume schema definitions |
| `/src/core/errors.py` | Error definitions | Add suspension-related errors |
| `/src/core/loop_execution_strategy.py` | Loop execution | Add loop state preservation for suspend/resume |

### 3.2 New Files to Create

| File Path | Description | Purpose |
|-----------|-------------|---------|
| `/src/core/checkpoint_manager.py` | Checkpoint management | Save/load execution checkpoints |
| `/src/core/suspend_context.py` | Suspension context | Handle suspend/resume data flow |
| `/src/core/resumable_plugin_base.py` | Resumable plugin interface | Base class for suspendable plugins |
| `/src/cli/checkpoint.py` | CLI checkpoint commands | List, inspect, clean checkpoints |
| `/src/models/checkpoint.py` | Checkpoint data models | Pydantic models for checkpoints |
| `/src/core/events.py` | Event system | Pipeline event bus for real-time updates |
| `/src/api/events.py` | SSE endpoints | Server-sent events for frontend |

### 3.3 Files for Testing

| File Path | Description | Test Coverage |
|-----------|-------------|---------------|
| `/tests/test_checkpoint_manager.py` | Checkpoint tests | Save/load/restore functionality |
| `/tests/test_suspend_resume.py` | Integration tests | End-to-end suspend/resume |
| `/tests/test_resumable_plugins.py` | Plugin suspension tests | Plugin-level suspend/resume |
| `/tests/test_checkpoint_cli.py` | CLI command tests | Checkpoint management commands |
| `/tests/test_concurrent_resume.py` | Concurrency tests | Multiple resume attempts |
| `/tests/test_loop_suspension.py` | Loop state tests | Loop preservation across suspend |
| `/tests/test_large_state.py` | Large object tests | Serialization of large contexts |
| `/tests/test_suspension_failures.py` | Error recovery tests | Suspension failure handling |
| `/tests/test_pipeline_events.py` | Event system tests | Event emission and delivery |

### 3.4 Documentation Files

| File Path | Description |
|-----------|-------------|
| `/docs/suspend-resume-guide.md` | User guide for suspend/resume |
| `/docs/checkpoint-architecture.md` | Technical architecture documentation |
| `/examples/suspend-resume-examples/` | Example pipelines using suspend/resume |

## 4. Detailed Implementation Steps

### Phase 1: Core Infrastructure (Week 1-2)

#### Step 1.1: Create Checkpoint Data Models

**File**: `/src/models/checkpoint.py` (NEW)

```python
from pydantic import BaseModel, Field
from typing import Dict, List, Any, Optional
from datetime import datetime
from enum import Enum

class CheckpointStatus(str, Enum):
    """Status of a checkpoint."""
    ACTIVE = "active"
    SUSPENDED = "suspended"
    EXPIRED = "expired"
    CORRUPTED = "corrupted"
    RESUMING = "resuming"  # New status for in-progress resume

class LoopStateCheckpoint(BaseModel):
    """Checkpoint data for loop execution state."""
    loop_id: str
    current_iteration: int
    total_iterations: Optional[int]
    iteration_results: List[Any] = Field(default_factory=list)
    loop_context: Dict[str, Any] = Field(default_factory=dict)

class StepCheckpoint(BaseModel):
    """Checkpoint data for a single step."""
    step_name: str
    status: str
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    error: Optional[str] = None
    outputs: Dict[str, Any] = Field(default_factory=dict)
    artifacts: List[Dict[str, Any]] = Field(default_factory=list)
    suspend_data: Optional[Dict[str, Any]] = None
    is_suspended: bool = False

class DAGStateCheckpoint(BaseModel):
    """Checkpoint data for DAG execution state."""
    completed_steps: List[str] = Field(default_factory=list)
    failed_steps: List[str] = Field(default_factory=list)
    skipped_steps: List[str] = Field(default_factory=list)
    running_steps: List[str] = Field(default_factory=list)
    pending_steps: List[str] = Field(default_factory=list)
    suspended_steps: List[str] = Field(default_factory=list)  # Track all suspended steps
    step_states: Dict[str, StepCheckpoint] = Field(default_factory=dict)
    conditional_outcomes: Dict[str, bool] = Field(default_factory=dict)
    
class ContextCheckpoint(BaseModel):
    """Checkpoint data for pipeline context."""
    data: Dict[str, Any] = Field(default_factory=dict)
    task_id: str
    pipeline_id: str
    artifacts: List[Dict[str, Any]] = Field(default_factory=list)
    provider_config: Optional[Dict[str, Any]] = None
    loop_states: Dict[str, LoopStateCheckpoint] = Field(default_factory=dict)  # Preserve loop states

class PipelineCheckpoint(BaseModel):
    """Complete pipeline execution checkpoint."""
    checkpoint_id: str = Field(description="Unique checkpoint identifier")
    task_id: str = Field(description="Task ID this checkpoint belongs to")
    pipeline_id: str = Field(description="Pipeline being executed")
    checkpoint_time: datetime = Field(default_factory=datetime.utcnow)
    status: CheckpointStatus = CheckpointStatus.ACTIVE
    
    # Execution state
    dag_state: DAGStateCheckpoint
    context: ContextCheckpoint
    
    # Suspension info
    suspended_at_steps: List[str] = Field(default_factory=list)  # Multiple suspended steps
    suspend_reasons: Dict[str, str] = Field(default_factory=dict)  # Step -> reason mapping
    suspend_data: Dict[str, Dict[str, Any]] = Field(default_factory=dict)  # Step -> data mapping
    
    # Resume info
    resume_schemas: Dict[str, Dict[str, Any]] = Field(default_factory=dict)  # Step -> schema mapping
    resume_required_fields: Dict[str, List[str]] = Field(default_factory=dict)  # Step -> fields mapping
    partial_resume_data: Dict[str, Any] = Field(default_factory=dict)  # Partial resume data
    
    # Metadata
    created_by: Optional[str] = None
    expires_at: Optional[datetime] = None
    checkpoint_size_bytes: Optional[int] = None
    is_resuming: bool = False  # Track if currently resuming
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
```

#### Step 1.2: Create Checkpoint Manager with Large Object Support

**File**: `/src/core/checkpoint_manager.py` (NEW)

```python
import json
import logging
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import uuid
import pickle
import base64

from src.core.artifact_manager import ArtifactManager
from src.models.checkpoint import (
    PipelineCheckpoint, 
    CheckpointStatus,
    DAGStateCheckpoint,
    ContextCheckpoint,
    StepCheckpoint,
    LoopStateCheckpoint
)

logger = logging.getLogger(__name__)

class CheckpointManager:
    """Manages pipeline execution checkpoints for suspend/resume functionality."""
    
    def __init__(self, artifact_manager: ArtifactManager):
        self.artifact_manager = artifact_manager
        self.checkpoint_dir = "checkpoints"
        self.metadata_file = "checkpoint_metadata.json"
        self.max_inline_size = 1024 * 1024  # 1MB limit for inline storage
        self.resume_lock = {}  # Simple in-memory lock for resume operations
        
    def create_checkpoint(
        self,
        task_id: str,
        pipeline_id: str,
        dag_state: 'DAGState',
        context: 'PipelineContext',
        suspended_at_steps: Optional[List[str]] = None,
        suspend_data: Optional[Dict[str, Dict[str, Any]]] = None,
        suspend_reasons: Optional[Dict[str, str]] = None,
        expires_in_hours: int = 168,  # 7 days default
        retry_count: int = 3
    ) -> str:
        """Create a new checkpoint for the current execution state with retry logic."""
        for attempt in range(retry_count):
            try:
                return self._create_checkpoint_internal(
                    task_id, pipeline_id, dag_state, context,
                    suspended_at_steps, suspend_data, suspend_reasons,
                    expires_in_hours
                )
            except Exception as e:
                if attempt < retry_count - 1:
                    logger.warning(f"Checkpoint creation attempt {attempt + 1} failed: {e}")
                    continue
                logger.error(f"Failed to create checkpoint after {retry_count} attempts: {e}")
                raise
    
    def _create_checkpoint_internal(
        self,
        task_id: str,
        pipeline_id: str,
        dag_state: 'DAGState',
        context: 'PipelineContext',
        suspended_at_steps: Optional[List[str]] = None,
        suspend_data: Optional[Dict[str, Dict[str, Any]]] = None,
        suspend_reasons: Optional[Dict[str, str]] = None,
        expires_in_hours: int = 168
    ) -> str:
        """Internal method to create checkpoint."""
        checkpoint_id = str(uuid.uuid4())
        
        # Convert DAGState to checkpoint format
        dag_checkpoint = self._serialize_dag_state(dag_state)
        
        # Convert PipelineContext to checkpoint format with large object handling
        context_checkpoint = self._serialize_context(context, task_id, checkpoint_id)
        
        # Create checkpoint object
        checkpoint = PipelineCheckpoint(
            checkpoint_id=checkpoint_id,
            task_id=task_id,
            pipeline_id=pipeline_id,
            dag_state=dag_checkpoint,
            context=context_checkpoint,
            suspended_at_steps=suspended_at_steps or [],
            suspend_data=suspend_data or {},
            suspend_reasons=suspend_reasons or {},
            status=CheckpointStatus.SUSPENDED if suspended_at_steps else CheckpointStatus.ACTIVE,
            expires_at=datetime.utcnow() + timedelta(hours=expires_in_hours)
        )
        
        # Calculate checkpoint size
        checkpoint_json = checkpoint.json()
        checkpoint.checkpoint_size_bytes = len(checkpoint_json.encode())
        
        # Save checkpoint to disk
        checkpoint_path = f"{self.checkpoint_dir}/{checkpoint_id}.json"
        self.artifact_manager.save_artifact(
            task_id,
            checkpoint_path,
            checkpoint_json,
            artifact_type="checkpoint"
        )
        
        # Update metadata
        self._update_checkpoint_metadata(task_id, checkpoint_id, checkpoint)
        
        logger.info(
            f"Created checkpoint {checkpoint_id} for task {task_id} "
            f"with {len(suspended_at_steps or [])} suspended steps ({checkpoint.checkpoint_size_bytes} bytes)"
        )
        
        return checkpoint_id
    
    def load_checkpoint(
        self, 
        task_id: str, 
        checkpoint_id: Optional[str] = None
    ) -> Optional[PipelineCheckpoint]:
        """Load a checkpoint by ID or get the latest checkpoint for a task."""
        try:
            if checkpoint_id:
                # Load specific checkpoint
                checkpoint_path = f"{self.checkpoint_dir}/{checkpoint_id}.json"
                checkpoint_data = self.artifact_manager.read_artifact(
                    task_id, 
                    checkpoint_path
                )
                checkpoint = PipelineCheckpoint.parse_raw(checkpoint_data)
                
                # Validate checkpoint
                if checkpoint.expires_at and checkpoint.expires_at < datetime.utcnow():
                    checkpoint.status = CheckpointStatus.EXPIRED
                    logger.warning(f"Checkpoint {checkpoint_id} has expired")
                
                # Load any external large objects
                self._load_large_objects(checkpoint, task_id)
                
                return checkpoint
            else:
                # Get latest valid checkpoint
                metadata = self._load_checkpoint_metadata(task_id)
                if not metadata:
                    return None
                
                # Find latest non-expired checkpoint
                valid_checkpoints = [
                    (cid, meta) for cid, meta in metadata.items()
                    if meta.get("expires_at", "") > datetime.utcnow().isoformat()
                    and meta.get("status") not in ["resuming", "corrupted"]
                ]
                
                if not valid_checkpoints:
                    return None
                
                # Sort by creation time and get latest
                latest = sorted(
                    valid_checkpoints,
                    key=lambda x: x[1].get("created_at", ""),
                    reverse=True
                )[0]
                
                return self.load_checkpoint(task_id, latest[0])
                
        except Exception as e:
            logger.error(f"Error loading checkpoint: {e}")
            return None
    
    def start_resume(self, checkpoint_id: str) -> bool:
        """Mark checkpoint as resuming and check for concurrent resume attempts."""
        if checkpoint_id in self.resume_lock:
            logger.warning(f"Resume already in progress for checkpoint {checkpoint_id}")
            return False
        
        self.resume_lock[checkpoint_id] = datetime.utcnow()
        return True
    
    def complete_resume(self, checkpoint_id: str):
        """Mark resume as complete."""
        self.resume_lock.pop(checkpoint_id, None)
    
    def _serialize_dag_state(self, dag_state: 'DAGState') -> DAGStateCheckpoint:
        """Convert DAGState to checkpoint format with suspended steps tracking."""
        step_states = {}
        suspended_steps = []
        
        for step_name, status in dag_state._step_status.items():
            is_suspended = status.value == "suspended"
            if is_suspended:
                suspended_steps.append(step_name)
                
            step_checkpoint = StepCheckpoint(
                step_name=step_name,
                status=status.value,
                start_time=dag_state._step_start_times.get(step_name),
                end_time=dag_state._step_end_times.get(step_name),
                error=str(dag_state._step_errors.get(step_name)) if step_name in dag_state._step_errors else None,
                outputs=dag_state._step_outputs.get(step_name, {}),
                artifacts=dag_state._step_artifacts.get(step_name, []),
                is_suspended=is_suspended
            )
            step_states[step_name] = step_checkpoint
        
        return DAGStateCheckpoint(
            completed_steps=list(dag_state._completed_steps),
            failed_steps=list(dag_state._failed_steps),
            skipped_steps=list(dag_state._skipped_steps),
            running_steps=list(dag_state._running_steps),
            pending_steps=list(dag_state._pending_steps),
            suspended_steps=suspended_steps,
            step_states=step_states,
            conditional_outcomes=dict(dag_state._conditional_outcomes)
        )
    
    def _serialize_context(self, context: 'PipelineContext', task_id: str, checkpoint_id: str) -> ContextCheckpoint:
        """Convert PipelineContext to checkpoint format with large object handling."""
        # Extract serializable data from context
        context_data = {}
        large_objects = {}
        
        for key, value in context._data.items():
            try:
                # Check size when serialized
                value_json = json.dumps(value)
                if len(value_json) > self.max_inline_size:
                    # Store large object separately
                    large_object_id = f"{checkpoint_id}_{key}"
                    self._save_large_object(value, task_id, large_object_id)
                    context_data[key] = {"__large_object__": large_object_id}
                else:
                    context_data[key] = value
            except (TypeError, ValueError):
                # Try pickle for non-JSON serializable objects
                try:
                    pickled = base64.b64encode(pickle.dumps(value)).decode('utf-8')
                    if len(pickled) > self.max_inline_size:
                        large_object_id = f"{checkpoint_id}_{key}"
                        self._save_large_object(value, task_id, large_object_id)
                        context_data[key] = {"__large_object__": large_object_id}
                    else:
                        context_data[key] = {"__pickled__": pickled}
                except Exception:
                    logger.warning(f"Skipping non-serializable context key: {key}")
        
        # Get provider config if available (don't serialize actual provider)
        provider_config = None
        if hasattr(context, '_provider') and context._provider:
            provider_config = {
                "provider_type": type(context._provider).__name__,
                "model": getattr(context._provider, 'model', None)
            }
        
        # Extract loop states
        loop_states = {}
        if hasattr(context, '_loop_states'):
            for loop_id, loop_state in context._loop_states.items():
                loop_states[loop_id] = LoopStateCheckpoint(
                    loop_id=loop_id,
                    current_iteration=loop_state.get('current_iteration', 0),
                    total_iterations=loop_state.get('total_iterations'),
                    iteration_results=loop_state.get('iteration_results', []),
                    loop_context=loop_state.get('context', {})
                )
        
        return ContextCheckpoint(
            data=context_data,
            task_id=context.task_id,
            pipeline_id=getattr(context, 'pipeline_id', 'unknown'),
            artifacts=[a.__dict__ for a in context.get_saved_artifacts()],
            provider_config=provider_config,
            loop_states=loop_states
        )
    
    def _save_large_object(self, obj: Any, task_id: str, object_id: str):
        """Save large object as separate artifact."""
        try:
            # Try JSON first
            obj_data = json.dumps(obj)
            file_ext = ".json"
        except (TypeError, ValueError):
            # Fall back to pickle
            obj_data = base64.b64encode(pickle.dumps(obj)).decode('utf-8')
            file_ext = ".pkl"
        
        path = f"{self.checkpoint_dir}/large_objects/{object_id}{file_ext}"
        self.artifact_manager.save_artifact(
            task_id,
            path,
            obj_data,
            artifact_type="large_object"
        )
    
    def _load_large_objects(self, checkpoint: PipelineCheckpoint, task_id: str):
        """Load large objects referenced in checkpoint."""
        for key, value in checkpoint.context.data.items():
            if isinstance(value, dict):
                if "__large_object__" in value:
                    object_id = value["__large_object__"]
                    obj = self._load_large_object(task_id, object_id)
                    if obj is not None:
                        checkpoint.context.data[key] = obj
                elif "__pickled__" in value:
                    try:
                        checkpoint.context.data[key] = pickle.loads(
                            base64.b64decode(value["__pickled__"])
                        )
                    except Exception as e:
                        logger.error(f"Failed to unpickle object: {e}")
    
    def _load_large_object(self, task_id: str, object_id: str) -> Any:
        """Load large object from separate artifact."""
        # Try JSON first
        try:
            path = f"{self.checkpoint_dir}/large_objects/{object_id}.json"
            data = self.artifact_manager.read_artifact(task_id, path)
            return json.loads(data)
        except:
            pass
        
        # Try pickle
        try:
            path = f"{self.checkpoint_dir}/large_objects/{object_id}.pkl"
            data = self.artifact_manager.read_artifact(task_id, path)
            return pickle.loads(base64.b64decode(data))
        except Exception as e:
            logger.error(f"Failed to load large object {object_id}: {e}")
            return None
    
    # ... (rest of the methods remain the same as in original plan)
```

#### Step 1.3: Enhance DAGState for Serialization and Loop Support

**File**: `/src/core/dag_state.py` (MODIFY)

Add serialization capabilities and loop state tracking:

```python
# Add to imports
from typing import Dict, Any, Set
import json

# Add to DAGState class
def __init__(self, total_steps: int):
    # ... existing init code ...
    self._suspended_steps: Set[str] = set()
    self._loop_states: Dict[str, Dict[str, Any]] = {}  # Track loop execution states

def to_dict(self) -> Dict[str, Any]:
    """Serialize DAGState to dictionary for checkpointing."""
    return {
        "completed_steps": list(self._completed_steps),
        "failed_steps": list(self._failed_steps),
        "skipped_steps": list(self._skipped_steps),
        "running_steps": list(self._running_steps),
        "pending_steps": list(self._pending_steps),
        "suspended_steps": list(self._suspended_steps),
        "step_status": {k: v.value for k, v in self._step_status.items()},
        "step_errors": {k: str(v) for k, v in self._step_errors.items()},
        "step_outputs": dict(self._step_outputs),
        "step_artifacts": dict(self._step_artifacts),
        "step_start_times": dict(self._step_start_times),
        "step_end_times": dict(self._step_end_times),
        "conditional_outcomes": dict(self._conditional_outcomes),
        "loop_states": dict(self._loop_states),
        "start_time": self._start_time,
        "end_time": self._end_time
    }

@classmethod
def from_dict(cls, data: Dict[str, Any], total_steps: int) -> 'DAGState':
    """Restore DAGState from dictionary."""
    state = cls(total_steps)
    
    # Restore sets
    state._completed_steps = set(data.get("completed_steps", []))
    state._failed_steps = set(data.get("failed_steps", []))
    state._skipped_steps = set(data.get("skipped_steps", []))
    state._running_steps = set(data.get("running_steps", []))
    state._pending_steps = set(data.get("pending_steps", []))
    state._suspended_steps = set(data.get("suspended_steps", []))
    
    # Restore step data
    for step, status_str in data.get("step_status", {}).items():
        state._step_status[step] = StepStatus(status_str)
    
    state._step_errors = {k: Exception(v) for k, v in data.get("step_errors", {}).items()}
    state._step_outputs = data.get("step_outputs", {})
    state._step_artifacts = data.get("step_artifacts", {})
    state._step_start_times = data.get("step_start_times", {})
    state._step_end_times = data.get("step_end_times", {})
    state._conditional_outcomes = data.get("conditional_outcomes", {})
    state._loop_states = data.get("loop_states", {})
    
    # Restore timing
    state._start_time = data.get("start_time")
    state._end_time = data.get("end_time")
    
    return state

def mark_suspended(self, step_name: str) -> None:
    """Mark a step as suspended."""
    self._running_steps.discard(step_name)
    self._suspended_steps.add(step_name)
    self._step_status[step_name] = StepStatus.SUSPENDED  # Need to add this status
    self._step_end_times[step_name] = time.time()

def mark_resumed(self, step_name: str) -> None:
    """Mark a suspended step as resumed."""
    self._suspended_steps.discard(step_name)
    self._running_steps.add(step_name)
    self._step_status[step_name] = StepStatus.RUNNING

def is_suspended(self, step_name: str) -> bool:
    """Check if a step is suspended."""
    return step_name in self._suspended_steps

def all_suspended_steps_resumed(self) -> bool:
    """Check if all suspended steps have been resumed."""
    return len(self._suspended_steps) == 0

def update_loop_state(self, loop_id: str, state: Dict[str, Any]) -> None:
    """Update loop execution state."""
    self._loop_states[loop_id] = state

def get_loop_state(self, loop_id: str) -> Optional[Dict[str, Any]]:
    """Get loop execution state."""
    return self._loop_states.get(loop_id)
```

### Phase 2: Plugin Suspension Interface (Week 2-3)

[Previous Phase 2 content remains the same]

### Phase 3: DAG Executor Enhancement (Week 3-4)

#### Step 3.1: Add Suspension Support to DAG Executor with Multiple Steps

**File**: `/src/core/dag_executor.py` (MODIFY)

Add suspension handling for multiple steps:

```python
# Add to imports
from src.core.checkpoint_manager import CheckpointManager
from src.core.resumable_plugin_base import PluginSuspendedException
from src.models.checkpoint import PipelineCheckpoint

# Add to DAGExecutor.__init__
self.checkpoint_manager = CheckpointManager(container.get_artifact_manager())
self.checkpoint_interval = 5  # Create checkpoint every N completed steps
self.steps_since_checkpoint = 0
self.is_resuming = False
self.resume_checkpoint: Optional[PipelineCheckpoint] = None
self.suspended_steps: Dict[str, Dict[str, Any]] = {}  # Track suspended steps

# Add new method
async def resume_from_checkpoint(
    self,
    context: PipelineContext,
    steps: List[StepConfig],
    checkpoint_id: Optional[str] = None
) -> None:
    """Resume execution from a checkpoint."""
    # Load checkpoint
    checkpoint = self.checkpoint_manager.load_checkpoint(
        context.task_id,
        checkpoint_id
    )
    
    if not checkpoint:
        raise ValueError(f"No valid checkpoint found for task {context.task_id}")
    
    # Check if already resuming
    if not self.checkpoint_manager.start_resume(checkpoint.checkpoint_id):
        raise RuntimeError(f"Resume already in progress for checkpoint {checkpoint.checkpoint_id}")
    
    try:
        logger.info(
            f"Resuming task {context.task_id} from checkpoint {checkpoint.checkpoint_id} "
            f"(suspended at steps: {checkpoint.suspended_at_steps})"
        )
        
        # Restore DAG state
        self._dag_state = DAGState.from_dict(
            checkpoint.dag_state.dict(),
            len(steps)
        )
        
        # Restore context data
        for key, value in checkpoint.context.data.items():
            if key not in context:
                context[key] = value
        
        # Restore loop states
        if hasattr(context, '_loop_states'):
            context._loop_states = {}
            for loop_id, loop_state in checkpoint.context.loop_states.items():
                context._loop_states[loop_id] = loop_state.dict()
        
        # Mark that we're resuming
        self.is_resuming = True
        self.resume_checkpoint = checkpoint
        
        # Inject resume data for all suspended steps
        for step_name in checkpoint.suspended_at_steps:
            resume_key = f"{step_name}_resume_data"
            resume_data = context.get(resume_key)
            if resume_data:
                context[resume_key] = resume_data
                # Mark step as ready to resume
                self._dag_state.mark_resumed(step_name)
        
        # Continue execution
        await self.executeDAG(context, steps)
        
    finally:
        self.checkpoint_manager.complete_resume(checkpoint.checkpoint_id)

# Modify _execute_step method
async def _execute_step(self, step: StepConfig, context: PipelineContext) -> None:
    """Execute a single step in the DAG."""
    try:
        # Set current step in context
        context['_current_step'] = step.name
        
        # Check if step is already suspended
        if self._dag_state.is_suspended(step.name):
            # Check if we have resume data
            resume_key = f"{step.name}_resume_data"
            if resume_key not in context:
                logger.info(f"Step {step.name} is suspended, waiting for resume data")
                return
        
        # Mark step as running
        self._dag_state.mark_running(step.name)
        if self._progress_callback:
            self._report_progress(step.name, StepStatus.RUNNING)
        
        # Skip if already completed (during resume)
        if self.is_resuming and step.name in self._dag_state._completed_steps:
            logger.info(f"Skipping already completed step: {step.name}")
            return
        
        # Get and execute the plugin
        plugin = await self._plugin_executor.get_plugin(step.plugin)
        
        try:
            # Execute plugin (existing logic)
            result = await self._plugin_invoker.invoke(plugin, context, step)
            
            # Handle successful completion
            self._plugin_output_handler.handle_output(result, step.name, context)
            self._dag_state.mark_completed(step.name)
            
            # Create checkpoint periodically
            self.steps_since_checkpoint += 1
            if self.steps_since_checkpoint >= self.checkpoint_interval:
                await self._create_checkpoint(context, step.name)
                self.steps_since_checkpoint = 0
                
        except PluginSuspendedException as e:
            # Handle suspension
            logger.info(f"Step {step.name} suspended: {e.suspend_info.get('reason')}")
            
            # Track suspended step
            self.suspended_steps[step.name] = e.suspend_info
            
            # Mark step as suspended
            self._dag_state.mark_suspended(step.name)
            
            # Check if we need to create a checkpoint
            if await self._should_create_suspension_checkpoint():
                # Create suspension checkpoint with all suspended steps
                checkpoint_id = self.checkpoint_manager.create_checkpoint(
                    task_id=context.task_id,
                    pipeline_id=getattr(context, 'pipeline_id', 'unknown'),
                    dag_state=self._dag_state,
                    context=context,
                    suspended_at_steps=list(self.suspended_steps.keys()),
                    suspend_data=self.suspended_steps,
                    suspend_reasons={k: v.get('reason', '') for k, v in self.suspended_steps.items()}
                )
                
                # Store checkpoint ID in context for retrieval
                context['_suspension_checkpoint_id'] = checkpoint_id
                
                # Only raise pipeline suspension if all parallel steps are done
                if await self._all_parallel_steps_complete():
                    raise PipelineSuspendedException(
                        f"Pipeline suspended at steps: {list(self.suspended_steps.keys())}",
                        checkpoint_id=checkpoint_id,
                        suspend_info={"suspended_steps": self.suspended_steps}
                    )
            
    except PipelineSuspendedException:
        # Re-raise suspension exceptions
        raise
    except Exception as e:
        # Handle other errors (existing logic)
        self._dag_state.mark_failed(step.name, e)
        if self._progress_callback:
            self._report_progress(step.name, StepStatus.FAILED, error=e)
        
        if step.fail_on_error:
            raise
        else:
            logger.warning(f"Step {step.name} failed but continuing: {str(e)}")

async def _should_create_suspension_checkpoint(self) -> bool:
    """Determine if we should create a suspension checkpoint."""
    # Create checkpoint when all currently running steps are either completed or suspended
    running_count = len(self._dag_state._running_steps)
    return running_count == 0

async def _all_parallel_steps_complete(self) -> bool:
    """Check if all parallel steps are complete or suspended."""
    # Check if there are any steps that could still run
    return len(self._dag_state._running_steps) == 0 and len(self._dag_state._pending_steps) == 0
```

### Phase 4: CLI Integration (Week 4-5)

[Previous Phase 4 content remains the same]

### Phase 5: Testing (Week 5)

#### Step 5.1: Checkpoint Manager Tests

[Previous test content plus new tests]

#### Step 5.2: Concurrent Resume Tests

**File**: `/tests/test_concurrent_resume.py` (NEW)

```python
import pytest
import asyncio
from unittest.mock import Mock, patch

from src.core.checkpoint_manager import CheckpointManager
from src.core.dag_executor import DAGExecutor
from src.core.pipeline_definition import PipelineDefinition

class TestConcurrentResume:
    """Test suite for concurrent resume handling."""
    
    @pytest.mark.asyncio
    async def test_concurrent_resume_attempts(self, container):
        """Test that only first resume attempt succeeds."""
        checkpoint_manager = CheckpointManager(container.get_artifact_manager())
        
        # Create a checkpoint
        checkpoint_id = "test-checkpoint-123"
        
        # First resume should succeed
        assert checkpoint_manager.start_resume(checkpoint_id) == True
        
        # Second resume should fail
        assert checkpoint_manager.start_resume(checkpoint_id) == False
        
        # Complete first resume
        checkpoint_manager.complete_resume(checkpoint_id)
        
        # Now another resume should succeed
        assert checkpoint_manager.start_resume(checkpoint_id) == True
    
    @pytest.mark.asyncio
    async def test_multiple_suspended_steps(self, container):
        """Test handling of multiple suspended steps."""
        dag_executor = DAGExecutor(container)
        
        # Mock suspended steps
        dag_executor.suspended_steps = {
            "approval_1": {"reason": "Awaiting approval 1"},
            "approval_2": {"reason": "Awaiting approval 2"}
        }
        
        # Should not create checkpoint until all parallel steps complete
        assert not await dag_executor._should_create_suspension_checkpoint()
        
        # Mark running steps as empty
        dag_executor._dag_state._running_steps = set()
        
        # Now should create checkpoint
        assert await dag_executor._should_create_suspension_checkpoint()
```

#### Step 5.3: Loop State Preservation Tests

**File**: `/tests/test_loop_suspension.py` (NEW)

```python
import pytest
from src.core.dag_state import DAGState
from src.core.context import PipelineContext

class TestLoopSuspension:
    """Test suite for loop state preservation during suspend/resume."""
    
    def test_loop_state_serialization(self):
        """Test that loop states are preserved in checkpoints."""
        dag_state = DAGState(5)
        
        # Add loop state
        dag_state.update_loop_state("loop_1", {
            "current_iteration": 3,
            "total_iterations": 10,
            "iteration_results": [1, 2, 3],
            "context": {"sum": 6}
        })
        
        # Serialize
        state_dict = dag_state.to_dict()
        
        # Verify loop state included
        assert "loop_states" in state_dict
        assert "loop_1" in state_dict["loop_states"]
        assert state_dict["loop_states"]["loop_1"]["current_iteration"] == 3
        
        # Restore
        restored_state = DAGState.from_dict(state_dict, 5)
        loop_state = restored_state.get_loop_state("loop_1")
        
        assert loop_state is not None
        assert loop_state["current_iteration"] == 3
        assert loop_state["iteration_results"] == [1, 2, 3]
    
    @pytest.mark.asyncio
    async def test_loop_resume_from_checkpoint(self, container):
        """Test resuming a pipeline within a loop."""
        # This would test the full integration with LoopExecutionStrategy
        pass
```

#### Step 5.4: Large State Serialization Tests

**File**: `/tests/test_large_state.py` (NEW)

```python
import pytest
from src.core.checkpoint_manager import CheckpointManager
from src.core.context import PipelineContext

class TestLargeState:
    """Test suite for large object serialization."""
    
    def test_large_object_handling(self, mock_artifact_manager):
        """Test serialization of large objects in context."""
        checkpoint_manager = CheckpointManager(mock_artifact_manager)
        
        # Create context with large object
        context = PipelineContext("test-task", mock_artifact_manager)
        large_data = {"data": "x" * (2 * 1024 * 1024)}  # 2MB string
        context["large_key"] = large_data
        
        # Serialize context
        checkpoint_id = "test-checkpoint"
        context_checkpoint = checkpoint_manager._serialize_context(
            context, "test-task", checkpoint_id
        )
        
        # Verify large object reference
        assert "__large_object__" in context_checkpoint.data["large_key"]
        
        # Verify save_artifact was called for large object
        save_calls = mock_artifact_manager.save_artifact.call_args_list
        large_object_calls = [
            call for call in save_calls 
            if "large_objects" in call[0][1]
        ]
        assert len(large_object_calls) > 0
    
    def test_non_json_serializable_objects(self, mock_artifact_manager):
        """Test handling of non-JSON serializable objects."""
        checkpoint_manager = CheckpointManager(mock_artifact_manager)
        
        # Create context with custom object
        class CustomObject:
            def __init__(self, value):
                self.value = value
        
        context = PipelineContext("test-task", mock_artifact_manager)
        context["custom"] = CustomObject(42)
        
        # Serialize context
        checkpoint_id = "test-checkpoint"
        context_checkpoint = checkpoint_manager._serialize_context(
            context, "test-task", checkpoint_id
        )
        
        # Verify pickled object
        assert "__pickled__" in context_checkpoint.data["custom"] or \
               "__large_object__" in context_checkpoint.data["custom"]
```

#### Step 5.5: Suspension Failure Tests

**File**: `/tests/test_suspension_failures.py` (NEW)

```python
import pytest
from unittest.mock import Mock, patch
from src.core.checkpoint_manager import CheckpointManager

class TestSuspensionFailures:
    """Test suite for suspension failure handling."""
    
    def test_checkpoint_creation_retry(self, mock_artifact_manager):
        """Test retry logic for checkpoint creation failures."""
        checkpoint_manager = CheckpointManager(mock_artifact_manager)
        
        # Mock save_artifact to fail twice then succeed
        call_count = 0
        def side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise Exception("Storage failure")
            return None
        
        mock_artifact_manager.save_artifact.side_effect = side_effect
        
        # Create checkpoint with retry
        mock_dag_state = Mock()
        mock_dag_state._completed_steps = set()
        mock_dag_state._failed_steps = set()
        mock_dag_state._running_steps = set()
        mock_dag_state._pending_steps = set()
        mock_dag_state._suspended_steps = set()
        mock_dag_state._step_status = {}
        mock_dag_state._step_errors = {}
        mock_dag_state._step_outputs = {}
        mock_dag_state._step_artifacts = {}
        mock_dag_state._step_start_times = {}
        mock_dag_state._step_end_times = {}
        mock_dag_state._conditional_outcomes = {}
        mock_dag_state._loop_states = {}
        
        mock_context = Mock()
        mock_context._data = {}
        mock_context.task_id = "test-task"
        mock_context.get_saved_artifacts = Mock(return_value=[])
        
        # Should succeed after retries
        checkpoint_id = checkpoint_manager.create_checkpoint(
            task_id="test-task",
            pipeline_id="test-pipeline",
            dag_state=mock_dag_state,
            context=mock_context,
            retry_count=3
        )
        
        assert checkpoint_id is not None
        assert call_count == 3
    
    def test_checkpoint_creation_final_failure(self, mock_artifact_manager):
        """Test that checkpoint creation fails after all retries."""
        checkpoint_manager = CheckpointManager(mock_artifact_manager)
        
        # Mock save_artifact to always fail
        mock_artifact_manager.save_artifact.side_effect = Exception("Permanent failure")
        
        mock_dag_state = Mock()
        mock_dag_state._completed_steps = set()
        mock_dag_state._failed_steps = set()
        mock_dag_state._running_steps = set()
        mock_dag_state._pending_steps = set()
        mock_dag_state._suspended_steps = set()
        mock_dag_state._step_status = {}
        mock_dag_state._step_errors = {}
        mock_dag_state._step_outputs = {}
        mock_dag_state._step_artifacts = {}
        mock_dag_state._step_start_times = {}
        mock_dag_state._step_end_times = {}
        mock_dag_state._conditional_outcomes = {}
        mock_dag_state._loop_states = {}
        
        mock_context = Mock()
        mock_context._data = {}
        mock_context.task_id = "test-task"
        mock_context.get_saved_artifacts = Mock(return_value=[])
        
        # Should raise after all retries
        with pytest.raises(Exception, match="Permanent failure"):
            checkpoint_manager.create_checkpoint(
                task_id="test-task",
                pipeline_id="test-pipeline",
                dag_state=mock_dag_state,
                context=mock_context,
                retry_count=2
            )
```

### Phase 6: Documentation (Week 5-6)

[Previous Phase 6 content remains the same]

### Phase 7: Frontend Event System Integration (Week 6)

[Previous Phase 7 content remains the same]

## Additional Considerations

### 1. Monitoring & Observability

**Checkpoint Metrics**:
```python
# Add to CheckpointManager
def get_checkpoint_metrics(self) -> Dict[str, Any]:
    """Get metrics about checkpoint usage."""
    return {
        "total_checkpoints": len(self._get_all_checkpoints()),
        "active_suspensions": len(self.resume_lock),
        "average_checkpoint_size": self._calculate_average_size(),
        "checkpoint_creation_failures": self.creation_failure_count,
        "successful_resumes": self.successful_resume_count
    }
```

**Structured Logging**:
- Add checkpoint_id to all log messages during resume
- Log suspension reasons and resume data schemas
- Track time spent in suspended state

### 2. Performance Optimizations

**Checkpoint Compression**:
```python
import gzip

def _save_checkpoint_compressed(self, checkpoint_json: str, path: str):
    """Save checkpoint with compression for large states."""
    compressed = gzip.compress(checkpoint_json.encode())
    self.artifact_manager.save_artifact(
        task_id,
        f"{path}.gz",
        compressed,
        artifact_type="checkpoint",
        binary=True
    )
```

**Lazy Loading**:
- Load checkpoint metadata first
- Only load full checkpoint when needed
- Stream large objects instead of loading into memory

### 3. Debugging Support

**Checkpoint Inspector CLI**:
```bash
# Inspect checkpoint contents
praxis checkpoint inspect <checkpoint_id> --show-context --show-dag-state

# Compare checkpoints
praxis checkpoint diff <checkpoint_id_1> <checkpoint_id_2>

# Export checkpoint for debugging
praxis checkpoint export <checkpoint_id> --format=yaml
```

### 4. Migration Path

**For Existing Pipelines**:
1. All pipelines automatically support suspend/resume
2. Existing plugins continue to work (no suspension)
3. Gradual migration to ResumablePlugin base class
4. Checkpoint format versioning for future changes

### 5. Edge Case Handling

**Pipeline Definition Changes**:
- Detect if pipeline definition changed between suspend and resume
- Warn user but allow resume with compatible changes
- Fail fast for incompatible changes (missing steps, different dependencies)

**Artifact Cleanup**:
- Clean up partial artifacts if suspension fails
- Provide option to keep artifacts on failed resume
- Garbage collect orphaned large objects

## Success Metrics

1. **Functionality**: All suspension/resume features working correctly
2. **Performance**: Checkpoint creation < 100ms for typical pipelines
3. **Reliability**: 99.9% successful resume operations with retry logic
4. **Large State Support**: Handle context objects up to 1GB
5. **Concurrent Resume Protection**: 100% prevention of duplicate resumes
6. **Loop State Preservation**: Correct resume within loop iterations
7. **User Satisfaction**: Positive feedback on human-in-the-loop workflows
8. **Frontend Integration**: Real-time updates with < 100ms latency
9. **Error Recovery**: 95% of transient failures handled automatically

## Conclusion

This implementation plan provides a comprehensive approach to adding suspend/resume functionality to Praxis with full support for edge cases and testing. The design handles concurrent resume attempts, large state serialization, loop preservation, and suspension failures. The phased implementation ensures each component is properly tested before moving to the next phase.