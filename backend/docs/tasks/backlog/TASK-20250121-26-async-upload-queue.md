# TASK-20250121-05 - Add Async Upload Queue with Retry Logic
Status: BACKLOG
Priority: HIGH
Assignee: TBD
Created: 2025-01-21
Updated: 2025-01-21

## User Story
As a pipeline user
I want uploads to happen asynchronously in the background
So that my pipeline execution isn't slowed down by network operations

## Acceptance Criteria
- [ ] Upload queue processes uploads asynchronously after local save
- [ ] Failed uploads retry with exponential backoff
- [ ] Queue has configurable worker pool size
- [ ] Upload progress is tracked and can be queried
- [ ] Graceful shutdown waits for pending uploads or times out
- [ ] Failed uploads after all retries are logged but don't fail pipeline
- [ ] Memory usage bounded regardless of queue size
- [ ] Queue metrics available (pending, completed, failed)
- [ ] Priority support for critical artifacts
- [ ] Circuit breaker prevents repeated failures to same backend

## Gherkin Scenarios
```gherkin
Feature: Async Upload Queue

Scenario: Artifact uploads asynchronously
  Given hybrid storage mode with local and S3
  When a plugin saves a 10MB artifact
  Then the artifact is saved locally immediately
  And the S3 upload is queued
  And the plugin continues without waiting
  And eventually the artifact appears in S3

Scenario: Failed upload retries with backoff
  Given an upload fails due to network error
  When the retry logic activates
  Then it waits 1 second before first retry
  And doubles the wait time for each retry
  And stops after 3 attempts
  And logs the final failure

Scenario: Graceful shutdown
  Given 5 uploads are pending in the queue
  When the application shuts down
  Then it attempts to complete pending uploads
  And waits up to 30 seconds
  And cancels remaining uploads after timeout
  And logs which uploads were cancelled

Scenario: Circuit breaker activates
  Given S3 uploads have failed 10 times in a row
  When a new upload is queued
  Then the circuit breaker is open
  And the upload is marked as failed immediately
  And no network request is attempted
  And circuit breaker resets after cooldown period
```

## Testing & Validation Steps

### Unit Tests
- [ ] Test upload task creation and queueing
- [ ] Test retry logic with mock failures
- [ ] Test exponential backoff calculations
- [ ] Test queue size limits and memory bounds
- [ ] Test priority queue ordering
- [ ] Test circuit breaker state transitions
- [ ] Test graceful shutdown behavior
- [ ] Test metrics collection

### Integration Tests
- [ ] Queue processes uploads with real backends
- [ ] Network interruption triggers retries
- [ ] Multiple workers don't duplicate uploads
- [ ] Large queue doesn't exhaust memory
- [ ] Shutdown during active uploads

### Performance Tests
- [ ] Measure overhead of queueing vs direct upload
- [ ] Verify async operation doesn't block
- [ ] Test with 1000+ queued items
- [ ] Memory usage under load

## Behavioral Contract

### Upload Queue Architecture
```python
# src/core/storage/upload_queue.py

import asyncio
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, Any, Optional, Deque, Set, Callable
import logging

logger = logging.getLogger(__name__)

class UploadStatus(Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class Priority(Enum):
    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3

@dataclass
class UploadTask:
    """Represents a single upload task."""
    id: str
    backend: str
    key: str
    content: bytes
    metadata: Dict[str, Any]
    priority: Priority = Priority.NORMAL
    created_at: datetime = field(default_factory=datetime.utcnow)
    status: UploadStatus = UploadStatus.PENDING
    attempts: int = 0
    last_error: Optional[str] = None
    completed_at: Optional[datetime] = None
    
    def __lt__(self, other: "UploadTask") -> bool:
        """For priority queue ordering."""
        if self.priority.value != other.priority.value:
            return self.priority.value > other.priority.value
        return self.created_at < other.created_at

@dataclass
class CircuitBreakerState:
    """Tracks circuit breaker state per backend."""
    failure_count: int = 0
    last_failure: Optional[datetime] = None
    is_open: bool = False
    reset_at: Optional[datetime] = None

class UploadQueue:
    """Manages asynchronous uploads with retry and circuit breaker."""
    
    def __init__(
        self,
        storage_manager: "StorageManager",
        max_workers: int = 5,
        max_retries: int = 3,
        retry_delay: float = 1.0,
        retry_backoff: float = 2.0,
        max_queue_size: int = 10000,
        shutdown_timeout: float = 30.0,
        circuit_breaker_threshold: int = 10,
        circuit_breaker_timeout: float = 60.0,
    ):
        """
        Initialize upload queue.
        
        Args:
            storage_manager: Storage manager instance
            max_workers: Maximum concurrent upload workers
            max_retries: Maximum retry attempts per upload
            retry_delay: Initial retry delay in seconds
            retry_backoff: Exponential backoff multiplier
            max_queue_size: Maximum pending uploads
            shutdown_timeout: Graceful shutdown timeout
            circuit_breaker_threshold: Failures before circuit opens
            circuit_breaker_timeout: Circuit breaker reset time
        """
        self.storage_manager = storage_manager
        self.max_workers = max_workers
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.retry_backoff = retry_backoff
        self.max_queue_size = max_queue_size
        self.shutdown_timeout = shutdown_timeout
        self.circuit_breaker_threshold = circuit_breaker_threshold
        self.circuit_breaker_timeout = circuit_breaker_timeout
        
        # State
        self._queue: asyncio.PriorityQueue[UploadTask] = asyncio.PriorityQueue(
            maxsize=max_queue_size
        )
        self._workers: Set[asyncio.Task] = set()
        self._shutdown_event = asyncio.Event()
        self._tasks: Dict[str, UploadTask] = {}
        self._circuit_breakers: Dict[str, CircuitBreakerState] = {}
        
        # Metrics
        self.metrics = UploadQueueMetrics()
        
        # Start workers
        self._start_workers()
    
    def _start_workers(self) -> None:
        """Start worker tasks."""
        for i in range(self.max_workers):
            worker = asyncio.create_task(self._worker(f"worker-{i}"))
            self._workers.add(worker)
    
    async def _worker(self, name: str) -> None:
        """Worker coroutine that processes uploads."""
        logger.info(f"Upload worker {name} started")
        
        while not self._shutdown_event.is_set():
            try:
                # Wait for task with timeout
                task = await asyncio.wait_for(
                    self._queue.get(),
                    timeout=1.0
                )
                
                # Process upload
                await self._process_upload(task)
                
            except asyncio.TimeoutError:
                # No task available, check shutdown
                continue
            except Exception as e:
                logger.exception(f"Worker {name} error: {e}")
        
        logger.info(f"Upload worker {name} stopped")
    
    async def _process_upload(self, task: UploadTask) -> None:
        """Process a single upload task."""
        task.status = UploadStatus.IN_PROGRESS
        backend_name = task.backend
        
        # Check circuit breaker
        if self._is_circuit_open(backend_name):
            task.status = UploadStatus.FAILED
            task.last_error = "Circuit breaker open - too many failures"
            self.metrics.record_failure(backend_name)
            logger.warning(
                f"Upload skipped due to circuit breaker: {task.key} to {backend_name}"
            )
            return
        
        try:
            # Get backend
            backend = self.storage_manager.get_backend(backend_name)
            
            # Attempt upload
            start_time = time.time()
            result = await backend.save(
                task.key,
                task.content,
                metadata=task.metadata.get("metadata"),
                content_type=task.metadata.get("content_type")
            )
            
            # Success
            task.status = UploadStatus.COMPLETED
            task.completed_at = datetime.utcnow()
            upload_time = time.time() - start_time
            
            self.metrics.record_success(backend_name, len(task.content), upload_time)
            self._reset_circuit_breaker(backend_name)
            
            logger.info(
                f"Upload completed: {task.key} to {backend_name} "
                f"({len(task.content)} bytes in {upload_time:.2f}s)"
            )
            
        except Exception as e:
            task.attempts += 1
            task.last_error = str(e)
            
            # Check if should retry
            if task.attempts < self.max_retries:
                # Calculate backoff delay
                delay = self.retry_delay * (self.retry_backoff ** (task.attempts - 1))
                
                logger.warning(
                    f"Upload failed (attempt {task.attempts}/{self.max_retries}): "
                    f"{task.key} to {backend_name}. Retrying in {delay:.1f}s. Error: {e}"
                )
                
                # Re-queue with delay
                await asyncio.sleep(delay)
                task.status = UploadStatus.PENDING
                await self._queue.put(task)
                
            else:
                # Final failure
                task.status = UploadStatus.FAILED
                self.metrics.record_failure(backend_name)
                self._record_circuit_breaker_failure(backend_name)
                
                logger.error(
                    f"Upload failed permanently after {task.attempts} attempts: "
                    f"{task.key} to {backend_name}. Error: {e}"
                )
    
    async def enqueue(
        self,
        backend: str,
        key: str,
        content: bytes,
        metadata: Optional[Dict[str, Any]] = None,
        priority: Priority = Priority.NORMAL
    ) -> str:
        """
        Add an upload to the queue.
        
        Returns:
            Task ID for tracking
        """
        task_id = f"{backend}:{key}:{time.time()}"
        
        task = UploadTask(
            id=task_id,
            backend=backend,
            key=key,
            content=content,
            metadata=metadata or {},
            priority=priority
        )
        
        # Check queue size
        if self._queue.qsize() >= self.max_queue_size:
            raise StorageError(
                f"Upload queue full ({self.max_queue_size} items). "
                f"Cannot enqueue {key}"
            )
        
        self._tasks[task_id] = task
        await self._queue.put(task)
        self.metrics.record_enqueue()
        
        logger.debug(f"Enqueued upload: {key} to {backend} (priority: {priority.name})")
        
        return task_id
    
    def get_status(self, task_id: str) -> Optional[UploadTask]:
        """Get status of an upload task."""
        return self._tasks.get(task_id)
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get queue metrics."""
        return {
            "queue_size": self._queue.qsize(),
            "total_enqueued": self.metrics.total_enqueued,
            "total_completed": self.metrics.total_completed,
            "total_failed": self.metrics.total_failed,
            "backends": self.metrics.get_backend_stats(),
            "circuit_breakers": {
                backend: {
                    "is_open": state.is_open,
                    "failure_count": state.failure_count,
                    "reset_at": state.reset_at.isoformat() if state.reset_at else None
                }
                for backend, state in self._circuit_breakers.items()
            }
        }
    
    async def shutdown(self) -> None:
        """Gracefully shutdown the queue."""
        logger.info("Starting upload queue shutdown")
        self._shutdown_event.set()
        
        # Wait for workers with timeout
        try:
            await asyncio.wait_for(
                asyncio.gather(*self._workers),
                timeout=self.shutdown_timeout
            )
            logger.info("All upload workers stopped gracefully")
            
        except asyncio.TimeoutError:
            logger.warning(
                f"Upload queue shutdown timeout after {self.shutdown_timeout}s. "
                f"{self._queue.qsize()} uploads cancelled."
            )
            
            # Cancel remaining tasks
            while not self._queue.empty():
                try:
                    task = self._queue.get_nowait()
                    task.status = UploadStatus.CANCELLED
                    self.metrics.record_cancellation()
                except asyncio.QueueEmpty:
                    break
        
        # Cancel worker tasks
        for worker in self._workers:
            worker.cancel()
    
    def _is_circuit_open(self, backend: str) -> bool:
        """Check if circuit breaker is open for backend."""
        state = self._circuit_breakers.get(backend)
        if not state or not state.is_open:
            return False
        
        # Check if should reset
        if state.reset_at and datetime.utcnow() > state.reset_at:
            logger.info(f"Circuit breaker reset for {backend}")
            state.is_open = False
            state.failure_count = 0
            return False
        
        return True
    
    def _record_circuit_breaker_failure(self, backend: str) -> None:
        """Record failure for circuit breaker."""
        if backend not in self._circuit_breakers:
            self._circuit_breakers[backend] = CircuitBreakerState()
        
        state = self._circuit_breakers[backend]
        state.failure_count += 1
        state.last_failure = datetime.utcnow()
        
        if state.failure_count >= self.circuit_breaker_threshold:
            state.is_open = True
            state.reset_at = datetime.utcnow() + timedelta(
                seconds=self.circuit_breaker_timeout
            )
            logger.warning(
                f"Circuit breaker opened for {backend} after "
                f"{state.failure_count} failures. Reset at {state.reset_at}"
            )
    
    def _reset_circuit_breaker(self, backend: str) -> None:
        """Reset circuit breaker on success."""
        if backend in self._circuit_breakers:
            self._circuit_breakers[backend].failure_count = 0

@dataclass
class UploadQueueMetrics:
    """Tracks upload queue metrics."""
    total_enqueued: int = 0
    total_completed: int = 0
    total_failed: int = 0
    total_cancelled: int = 0
    backend_stats: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    
    def record_enqueue(self) -> None:
        self.total_enqueued += 1
    
    def record_success(self, backend: str, size: int, duration: float) -> None:
        self.total_completed += 1
        
        if backend not in self.backend_stats:
            self.backend_stats[backend] = {
                "completed": 0,
                "failed": 0,
                "total_bytes": 0,
                "total_duration": 0.0,
            }
        
        stats = self.backend_stats[backend]
        stats["completed"] += 1
        stats["total_bytes"] += size
        stats["total_duration"] += duration
    
    def record_failure(self, backend: str) -> None:
        self.total_failed += 1
        
        if backend not in self.backend_stats:
            self.backend_stats[backend] = {
                "completed": 0,
                "failed": 0,
                "total_bytes": 0,
                "total_duration": 0.0,
            }
        
        self.backend_stats[backend]["failed"] += 1
    
    def record_cancellation(self) -> None:
        self.total_cancelled += 1
    
    def get_backend_stats(self) -> Dict[str, Dict[str, Any]]:
        """Get backend statistics with computed metrics."""
        result = {}
        
        for backend, stats in self.backend_stats.items():
            completed = stats["completed"]
            avg_duration = (
                stats["total_duration"] / completed if completed > 0 else 0
            )
            avg_size = (
                stats["total_bytes"] / completed if completed > 0 else 0
            )
            
            result[backend] = {
                **stats,
                "avg_duration": avg_duration,
                "avg_size": avg_size,
                "success_rate": completed / (completed + stats["failed"])
                if (completed + stats["failed"]) > 0 else 0
            }
        
        return result
```

### Integration with ArtifactManager
```python
# Modification to src/core/artifacts/handler.py

class CloudUploadMiddleware:
    """Middleware that queues cloud uploads after local save."""
    
    def __init__(self, upload_queue: UploadQueue, storage_config: StorageConfig):
        self.upload_queue = upload_queue
        self.storage_config = storage_config
    
    async def process(
        self,
        command: ArtifactCommand,
        next_handler: Callable
    ) -> ArtifactCommand:
        """Process command and queue uploads."""
        # Let the command execute (local save)
        result = await next_handler(command)
        
        # If successful save and cloud storage configured
        if (
            result.status == CommandStatus.COMPLETED and
            command.operation == ArtifactOperation.SAVE and
            self.storage_config.mode in (StorageMode.CLOUD, StorageMode.HYBRID)
        ):
            # Queue uploads to cloud backends
            for backend in self.storage_config.backends:
                if backend != "local":
                    try:
                        await self.upload_queue.enqueue(
                            backend=backend,
                            key=f"{command.task_id}/{command.subdir}/{command.filename}"
                            if command.subdir else f"{command.task_id}/{command.filename}",
                            content=command.content,
                            metadata={
                                "content_type": command.content_type,
                                "metadata": command.metadata,
                            },
                            priority=Priority.NORMAL
                        )
                    except Exception as e:
                        logger.error(f"Failed to queue upload: {e}")
                        # Don't fail the command - upload is best effort
        
        return result
```

## Parent/Sub Tasks
- Parent Task: TASK-20250121-01 (Add Cloud Storage Support for Artifacts)
- Dependencies: 
  - TASK-20250121-02 (Storage Backend Abstraction)
  - TASK-20250121-03 (S3 Storage Backend)

## Cross-Task Validation
- Must integrate with storage backends
- Must be initialized by dependency container
- Must work with artifact command middleware
- Graceful shutdown must be called on app termination

## Implementation Details

### Files to Create

1. **src/core/storage/upload_queue.py**
   - Complete implementation as shown above
   - Comprehensive worker management
   - Circuit breaker logic
   - Metrics tracking

2. **tests/test_upload_queue.py**
   - Test queueing and processing
   - Test retry logic
   - Test circuit breaker
   - Test graceful shutdown

### Files to Modify

1. **src/core/artifacts/handler.py**
   - Add CloudUploadMiddleware
   - Register middleware in handler initialization

2. **src/core/dependency_container.py**
   - Initialize upload queue:
   ```python
   def _init_upload_queue(self) -> Optional[UploadQueue]:
       """Initialize upload queue if cloud storage configured."""
       config = get_storage_config()
       if config.mode in (StorageMode.CLOUD, StorageMode.HYBRID):
           return UploadQueue(
               storage_manager=self.get_storage_manager(),
               max_workers=5,
               max_retries=config.upload_retry_count,
               retry_delay=config.upload_retry_delay,
           )
       return None
   ```

3. **src/api/main.py** (or equivalent app startup)
   - Register shutdown handler:
   ```python
   @app.on_event("shutdown")
   async def shutdown_event():
       """Graceful shutdown."""
       if container.upload_queue:
           await container.upload_queue.shutdown()
   ```

### Testing Strategy

```python
# tests/test_upload_queue.py

@pytest.mark.asyncio
class TestUploadQueue:
    """Test upload queue functionality."""
    
    async def test_basic_upload(self, mock_storage_manager):
        """Test basic upload flow."""
        queue = UploadQueue(mock_storage_manager, max_workers=1)
        
        # Enqueue upload
        task_id = await queue.enqueue(
            backend="s3",
            key="test.txt",
            content=b"test content"
        )
        
        # Wait for processing
        await asyncio.sleep(0.1)
        
        # Check status
        status = queue.get_status(task_id)
        assert status.status == UploadStatus.COMPLETED
        
        # Verify upload called
        mock_backend = mock_storage_manager.get_backend.return_value
        mock_backend.save.assert_called_once()
    
    async def test_retry_logic(self, mock_storage_manager):
        """Test retry on failure."""
        queue = UploadQueue(
            mock_storage_manager,
            max_workers=1,
            max_retries=3,
            retry_delay=0.01
        )
        
        # Configure mock to fail twice then succeed
        mock_backend = mock_storage_manager.get_backend.return_value
        mock_backend.save.side_effect = [
            Exception("Network error"),
            Exception("Timeout"),
            {"ETag": "success"}
        ]
        
        task_id = await queue.enqueue("s3", "test.txt", b"content")
        
        # Wait for retries
        await asyncio.sleep(0.5)
        
        # Should eventually succeed
        status = queue.get_status(task_id)
        assert status.status == UploadStatus.COMPLETED
        assert status.attempts == 3
        assert mock_backend.save.call_count == 3
    
    async def test_circuit_breaker(self, mock_storage_manager):
        """Test circuit breaker activation."""
        queue = UploadQueue(
            mock_storage_manager,
            max_workers=1,
            circuit_breaker_threshold=2
        )
        
        # Configure mock to always fail
        mock_backend = mock_storage_manager.get_backend.return_value
        mock_backend.save.side_effect = Exception("Persistent failure")
        
        # Enqueue multiple uploads
        for i in range(5):
            await queue.enqueue("s3", f"test{i}.txt", b"content")
        
        # Wait for processing
        await asyncio.sleep(0.5)
        
        # Check metrics
        metrics = queue.get_metrics()
        
        # Circuit should be open after threshold
        assert metrics["circuit_breakers"]["s3"]["is_open"]
        
        # Later uploads should fail immediately
        assert metrics["total_failed"] >= 2
    
    async def test_graceful_shutdown(self, mock_storage_manager):
        """Test graceful shutdown."""
        queue = UploadQueue(mock_storage_manager, max_workers=2)
        
        # Enqueue several uploads
        for i in range(10):
            await queue.enqueue("s3", f"test{i}.txt", b"content")
        
        # Start shutdown
        shutdown_task = asyncio.create_task(queue.shutdown())
        
        # Should complete within timeout
        await asyncio.wait_for(shutdown_task, timeout=5.0)
        
        # Check some uploads were cancelled
        metrics = queue.get_metrics()
        assert metrics["total_cancelled"] > 0
```

### Performance Optimizations

1. **Memory Management**
   - Use weakref for large content when possible
   - Stream large files instead of loading to memory
   - Bounded queue size prevents unbounded growth

2. **Worker Pool**
   - Configurable worker count
   - Workers reused for multiple uploads
   - Graceful scaling based on load

3. **Circuit Breaker**
   - Prevents wasted attempts to failing backends
   - Automatic recovery after cooldown
   - Per-backend tracking

## Notes
- Upload queue is critical for good user experience
- Must not block pipeline execution
- Retry logic prevents transient failures
- Circuit breaker prevents cascading failures
- Metrics enable monitoring and debugging