# TASK-20250121-07 - Add Middleware to ArtifactCommandHandler
Status: BACKLOG
Priority: HIGH
Assignee: TBD
Created: 2025-01-21
Updated: 2025-01-21

## User Story
As a system architect
I want artifact saves to trigger cloud uploads automatically
So that cloud storage works transparently without changing existing code

## Acceptance Criteria
- [ ] CloudStorageMiddleware integrates with command handler
- [ ] Middleware triggers after successful local saves
- [ ] Upload failures don't fail the artifact command
- [ ] Middleware respects storage mode configuration
- [ ] Proper ordering with existing middleware
- [ ] Middleware can be disabled for testing
- [ ] Performance overhead < 5ms per save
- [ ] Comprehensive logging for debugging
- [ ] Works with all artifact types and sizes

## Gherkin Scenarios
```gherkin
Feature: Artifact Command Middleware

Scenario: Automatic cloud upload after save
  Given hybrid storage mode is configured
  When an artifact command saves a file
  Then the file is saved locally first
  And cloud upload is queued automatically
  And the command completes successfully
  And no code changes were needed

Scenario: Upload failure doesn't break save
  Given cloud storage is configured but unavailable
  When an artifact is saved
  Then local save succeeds
  And cloud upload is attempted
  And upload failure is logged
  But the save command returns success

Scenario: Middleware respects storage mode
  Given storage mode is "local"
  When an artifact is saved
  Then no cloud upload is attempted
  And no upload queue operations occur

Scenario: Middleware ordering
  Given multiple middleware are registered
  When a save command executes
  Then validation middleware runs first
  Then local save happens
  Then cloud middleware runs last
  And all middleware see consistent state
```

## Testing & Validation Steps

### Unit Tests
- [ ] Test middleware integration with handler
- [ ] Test upload queueing logic
- [ ] Test error handling doesn't propagate
- [ ] Test configuration mode checking
- [ ] Test middleware can be disabled
- [ ] Test with various artifact types
- [ ] Test middleware ordering

### Integration Tests
- [ ] Full pipeline with middleware active
- [ ] Multiple concurrent saves work correctly
- [ ] Upload queue receives all artifacts
- [ ] Middleware works with real backends

### Performance Tests
- [ ] Measure middleware overhead
- [ ] Ensure no blocking operations
- [ ] Test with high-frequency saves

## Behavioral Contract

### CloudStorageMiddleware Implementation
```python
# src/core/artifacts/middleware.py

import logging
from typing import Callable, Optional, Any
from dataclasses import dataclass

from ..storage import StorageConfig, StorageMode, UploadQueue, Priority
from .commands import ArtifactCommand, ArtifactOperation, CommandStatus
from .handler import Middleware

logger = logging.getLogger(__name__)

@dataclass
class CloudStorageMiddleware(Middleware):
    """
    Middleware that queues cloud uploads after successful local saves.
    
    This middleware should be registered AFTER the save operation
    to ensure it only runs on successful saves.
    """
    
    upload_queue: UploadQueue
    storage_config: StorageConfig
    enabled: bool = True
    
    @property
    def name(self) -> str:
        return "cloud_storage"
    
    async def process(
        self,
        command: ArtifactCommand,
        next_handler: Callable[[ArtifactCommand], ArtifactCommand]
    ) -> ArtifactCommand:
        """
        Process command and potentially queue uploads.
        
        Args:
            command: The artifact command being processed
            next_handler: The next middleware or handler in chain
            
        Returns:
            The processed command (unchanged)
        """
        # Execute the command first (local save)
        result = await next_handler(command)
        
        # Only process successful saves when enabled
        if not self.enabled:
            logger.debug("Cloud storage middleware disabled")
            return result
        
        if result.status != CommandStatus.COMPLETED:
            logger.debug(f"Skipping cloud upload for failed command: {result.status}")
            return result
        
        if command.operation != ArtifactOperation.SAVE:
            logger.debug(f"Skipping cloud upload for operation: {command.operation}")
            return result
        
        # Check storage mode
        if self.storage_config.mode == StorageMode.LOCAL:
            logger.debug("Local storage mode - no cloud upload")
            return result
        
        # Queue uploads for cloud backends
        await self._queue_uploads(command)
        
        return result
    
    async def _queue_uploads(self, command: ArtifactCommand) -> None:
        """Queue uploads to configured cloud backends."""
        # Build storage key
        key_parts = [command.task_id]
        if command.subdir:
            key_parts.append(command.subdir)
        key_parts.append(command.filename)
        storage_key = "/".join(key_parts)
        
        # Determine priority based on file type/size
        priority = self._determine_priority(command)
        
        # Get content bytes
        if isinstance(command.content, str):
            content_bytes = command.content.encode('utf-8')
        elif isinstance(command.content, bytes):
            content_bytes = command.content
        else:
            # JSON or other types
            import json
            content_bytes = json.dumps(command.content).encode('utf-8')
        
        # Queue for each cloud backend
        queued_count = 0
        for backend_name in self.storage_config.backends:
            if backend_name == "local":
                continue  # Skip local backend
            
            try:
                task_id = await self.upload_queue.enqueue(
                    backend=backend_name,
                    key=storage_key,
                    content=content_bytes,
                    metadata={
                        "content_type": command.content_type,
                        "metadata": command.metadata,
                        "task_id": command.task_id,
                        "filename": command.filename,
                    },
                    priority=priority
                )
                
                logger.info(
                    f"Queued upload to {backend_name}: {storage_key} "
                    f"(priority={priority.name}, task={task_id})"
                )
                queued_count += 1
                
            except Exception as e:
                # Log but don't fail the command
                logger.error(
                    f"Failed to queue upload to {backend_name}: {e}. "
                    f"Artifact saved locally but not uploaded."
                )
        
        if queued_count > 0:
            logger.debug(f"Queued {queued_count} uploads for {command.filename}")
    
    def _determine_priority(self, command: ArtifactCommand) -> Priority:
        """Determine upload priority based on artifact characteristics."""
        # Critical files get higher priority
        critical_extensions = {'.json', '.yml', '.yaml', '.config'}
        if any(command.filename.endswith(ext) for ext in critical_extensions):
            return Priority.HIGH
        
        # Large files get lower priority
        content_size = len(command.content) if isinstance(command.content, (str, bytes)) else 0
        if content_size > 10 * 1024 * 1024:  # 10MB
            return Priority.LOW
        
        # Default priority
        return Priority.NORMAL

class ValidationMiddleware(Middleware):
    """
    Middleware that validates commands before execution.
    
    This should be registered BEFORE the actual operation.
    """
    
    @property
    def name(self) -> str:
        return "validation"
    
    async def process(
        self,
        command: ArtifactCommand,
        next_handler: Callable[[ArtifactCommand], ArtifactCommand]
    ) -> ArtifactCommand:
        """Validate command before processing."""
        # Validate required fields
        if not command.task_id:
            raise ValueError("task_id is required")
        
        if not command.filename:
            raise ValueError("filename is required")
        
        if command.operation == ArtifactOperation.SAVE and command.content is None:
            raise ValueError("content is required for SAVE operation")
        
        # Validate filename
        if "/" in command.filename or "\\" in command.filename:
            raise ValueError(f"Invalid filename: {command.filename}")
        
        # Pass to next handler
        return await next_handler(command)

class MetricsMiddleware(Middleware):
    """Middleware that collects metrics about artifact operations."""
    
    def __init__(self):
        self.metrics = {
            "total_commands": 0,
            "saves": 0,
            "deletes": 0,
            "updates": 0,
            "errors": 0,
            "total_bytes": 0,
        }
    
    @property
    def name(self) -> str:
        return "metrics"
    
    async def process(
        self,
        command: ArtifactCommand,
        next_handler: Callable[[ArtifactCommand], ArtifactCommand]
    ) -> ArtifactCommand:
        """Collect metrics about the operation."""
        self.metrics["total_commands"] += 1
        
        # Track operation type
        if command.operation == ArtifactOperation.SAVE:
            self.metrics["saves"] += 1
            if isinstance(command.content, (str, bytes)):
                self.metrics["total_bytes"] += len(command.content)
        elif command.operation == ArtifactOperation.DELETE:
            self.metrics["deletes"] += 1
        elif command.operation == ArtifactOperation.UPDATE:
            self.metrics["updates"] += 1
        
        # Execute command
        try:
            result = await next_handler(command)
            if result.status == CommandStatus.FAILED:
                self.metrics["errors"] += 1
            return result
        except Exception as e:
            self.metrics["errors"] += 1
            raise
```

### Integration with ArtifactCommandHandler
```python
# Modifications to src/core/artifacts/handler.py

from typing import List, Optional
from .middleware import Middleware, ValidationMiddleware, CloudStorageMiddleware

class ArtifactCommandHandler:
    """Extended to support middleware chain."""
    
    def __init__(self, base_dir: Path):
        """Initialize with middleware support."""
        self.base_dir = Path(base_dir)
        self.command_history: List[ArtifactCommand] = []
        self._handlers = {}
        self._middleware: List[Middleware] = []
        self.setup_default_handlers()
    
    def add_middleware(self, middleware: Middleware) -> None:
        """
        Add middleware to the processing chain.
        
        Middleware are executed in the order they are added.
        """
        self._middleware.append(middleware)
        logger.info(f"Added middleware: {middleware.name}")
    
    def remove_middleware(self, name: str) -> bool:
        """Remove middleware by name."""
        for i, mw in enumerate(self._middleware):
            if mw.name == name:
                self._middleware.pop(i)
                logger.info(f"Removed middleware: {name}")
                return True
        return False
    
    def get_middleware(self) -> List[Middleware]:
        """Get list of registered middleware."""
        return self._middleware.copy()
    
    async def execute(self, command: ArtifactCommand) -> ArtifactCommand:
        """
        Execute command through middleware chain.
        
        Args:
            command: Command to execute
            
        Returns:
            Executed command with status
        """
        # Record in history
        self.command_history.append(command)
        
        # Build middleware chain
        async def final_handler(cmd: ArtifactCommand) -> ArtifactCommand:
            """The actual command handler."""
            handler = self._handlers.get(cmd.operation)
            if not handler:
                cmd.status = CommandStatus.FAILED
                cmd.error = f"No handler for operation: {cmd.operation}"
                return cmd
            
            try:
                result = await handler(cmd)
                cmd.status = CommandStatus.COMPLETED
                return cmd
            except Exception as e:
                logger.exception(f"Command execution failed: {e}")
                cmd.status = CommandStatus.FAILED
                cmd.error = str(e)
                return cmd
        
        # Build chain from middleware
        chain = final_handler
        for middleware in reversed(self._middleware):
            # Capture middleware in closure
            current_middleware = middleware
            previous_chain = chain
            
            async def new_chain(cmd: ArtifactCommand) -> ArtifactCommand:
                return await current_middleware.process(cmd, previous_chain)
            
            chain = new_chain
        
        # Execute through chain
        try:
            return await chain(command)
        except Exception as e:
            logger.exception(f"Middleware chain failed: {e}")
            command.status = CommandStatus.FAILED
            command.error = str(e)
            return command
    
    def setup_default_handlers(self):
        """Set up handlers and default middleware."""
        # Existing handler setup...
        self._handlers[ArtifactOperation.SAVE] = self._save_artifact
        self._handlers[ArtifactOperation.DELETE] = self._delete_artifact
        self._handlers[ArtifactOperation.UPDATE] = self._update_artifact
        
        # Add default validation middleware
        self.add_middleware(ValidationMiddleware())
```

### Dependency Container Integration
```python
# Modifications to src/core/dependency_container.py

def _init_artifact_command_handler(self) -> ArtifactCommandHandler:
    """Initialize artifact command handler with middleware."""
    handler = ArtifactCommandHandler(self.config.artifact_dir)
    
    # Add cloud storage middleware if configured
    storage_config = get_storage_config()
    if storage_config.mode in (StorageMode.CLOUD, StorageMode.HYBRID):
        upload_queue = self.get_upload_queue()
        if upload_queue:
            cloud_middleware = CloudStorageMiddleware(
                upload_queue=upload_queue,
                storage_config=storage_config
            )
            handler.add_middleware(cloud_middleware)
            logger.info("Added cloud storage middleware to artifact handler")
    
    # Add metrics middleware
    from src.core.artifacts.middleware import MetricsMiddleware
    handler.add_middleware(MetricsMiddleware())
    
    return handler
```

## Parent/Sub Tasks
- Parent Task: TASK-20250121-01 (Add Cloud Storage Support for Artifacts)
- Dependencies:
  - TASK-20250121-05 (Async Upload Queue)
  - TASK-20250121-04 (Storage Configuration)

## Cross-Task Validation
- Must work with upload queue
- Must respect storage configuration
- Must not break existing artifact operations
- Must maintain performance requirements

## Implementation Details

### Files to Create

1. **src/core/artifacts/middleware.py**
   - Complete middleware implementations
   - Base Middleware class/protocol
   - CloudStorageMiddleware
   - ValidationMiddleware
   - MetricsMiddleware

2. **tests/test_artifact_middleware.py**
   - Test middleware chain execution
   - Test cloud storage integration
   - Test error handling

### Files to Modify

1. **src/core/artifacts/handler.py**
   - Add middleware support to handler
   - Modify execute() to use middleware chain
   - Add middleware management methods

2. **src/core/artifacts/__init__.py**
   - Export middleware classes:
   ```python
   from .middleware import (
       Middleware,
       CloudStorageMiddleware,
       ValidationMiddleware,
       MetricsMiddleware,
   )
   ```

3. **src/core/dependency_container.py**
   - Initialize handler with middleware
   - Wire up cloud storage middleware when appropriate

### Testing Strategy

```python
# tests/test_artifact_middleware.py

@pytest.mark.asyncio
class TestArtifactMiddleware:
    """Test artifact command middleware."""
    
    async def test_middleware_chain_execution(self):
        """Test middleware are executed in order."""
        handler = ArtifactCommandHandler("/tmp")
        
        # Track execution order
        execution_order = []
        
        class OrderMiddleware(Middleware):
            def __init__(self, name: str):
                self._name = name
            
            @property
            def name(self) -> str:
                return self._name
            
            async def process(self, command, next_handler):
                execution_order.append(f"{self._name}_start")
                result = await next_handler(command)
                execution_order.append(f"{self._name}_end")
                return result
        
        # Add middleware
        handler.add_middleware(OrderMiddleware("first"))
        handler.add_middleware(OrderMiddleware("second"))
        
        # Execute command
        command = ArtifactCommand(
            operation=ArtifactOperation.SAVE,
            task_id="test",
            filename="test.txt",
            content="data"
        )
        
        await handler.execute(command)
        
        # Verify order
        assert execution_order == [
            "first_start",
            "second_start",
            "second_end",
            "first_end"
        ]
    
    async def test_cloud_storage_middleware(self, mock_upload_queue):
        """Test cloud storage middleware queues uploads."""
        storage_config = StorageConfig(
            mode=StorageMode.HYBRID,
            backends=frozenset(["local", "s3"])
        )
        
        middleware = CloudStorageMiddleware(
            upload_queue=mock_upload_queue,
            storage_config=storage_config
        )
        
        # Create successful save command
        command = ArtifactCommand(
            operation=ArtifactOperation.SAVE,
            task_id="task-123",
            filename="data.json",
            content='{"key": "value"}',
            content_type="application/json"
        )
        command.status = CommandStatus.COMPLETED
        
        # Process through middleware
        result = await middleware.process(
            command,
            lambda cmd: cmd  # Pass-through
        )
        
        # Verify upload was queued
        mock_upload_queue.enqueue.assert_called_once()
        call_args = mock_upload_queue.enqueue.call_args
        
        assert call_args.kwargs["backend"] == "s3"
        assert call_args.kwargs["key"] == "task-123/data.json"
        assert call_args.kwargs["priority"] == Priority.HIGH  # JSON files
    
    async def test_middleware_error_handling(self, mock_upload_queue):
        """Test middleware handles upload queue errors gracefully."""
        storage_config = StorageConfig(
            mode=StorageMode.CLOUD,
            backends=frozenset(["s3"])
        )
        
        middleware = CloudStorageMiddleware(
            upload_queue=mock_upload_queue,
            storage_config=storage_config
        )
        
        # Queue will raise error
        mock_upload_queue.enqueue.side_effect = Exception("Queue full")
        
        # Create command
        command = ArtifactCommand(
            operation=ArtifactOperation.SAVE,
            task_id="task-123",
            filename="test.txt",
            content="data"
        )
        command.status = CommandStatus.COMPLETED
        
        # Process should not raise
        result = await middleware.process(command, lambda cmd: cmd)
        
        # Command should still be successful
        assert result.status == CommandStatus.COMPLETED
        
        # Error should be logged
        mock_upload_queue.enqueue.assert_called_once()
    
    async def test_middleware_respects_storage_mode(self, mock_upload_queue):
        """Test middleware skips upload in local mode."""
        storage_config = StorageConfig(
            mode=StorageMode.LOCAL,
            backends=frozenset(["local"])
        )
        
        middleware = CloudStorageMiddleware(
            upload_queue=mock_upload_queue,
            storage_config=storage_config
        )
        
        command = ArtifactCommand(
            operation=ArtifactOperation.SAVE,
            task_id="task-123",
            filename="test.txt",
            content="data"
        )
        command.status = CommandStatus.COMPLETED
        
        await middleware.process(command, lambda cmd: cmd)
        
        # Should not queue any uploads
        mock_upload_queue.enqueue.assert_not_called()
    
    def test_middleware_management(self):
        """Test adding and removing middleware."""
        handler = ArtifactCommandHandler("/tmp")
        
        # Add middleware
        validation = ValidationMiddleware()
        handler.add_middleware(validation)
        
        assert len(handler.get_middleware()) == 1
        assert handler.get_middleware()[0].name == "validation"
        
        # Remove middleware
        assert handler.remove_middleware("validation") is True
        assert len(handler.get_middleware()) == 0
        
        # Remove non-existent
        assert handler.remove_middleware("missing") is False
```

### Performance Considerations

1. **Non-blocking Operations**
   - Upload queueing must be fast (< 5ms)
   - No synchronous I/O in middleware
   - Use async throughout

2. **Memory Efficiency**
   - Don't duplicate large content
   - Pass references when possible
   - Clear references after queueing

3. **Error Isolation**
   - Upload failures don't affect saves
   - Middleware errors are logged
   - Chain continues on non-critical errors

## Notes
- Middleware pattern provides clean separation of concerns
- Cloud uploads happen transparently to plugins
- Order of middleware execution is important
- Performance overhead must be minimal
- Error handling is critical for reliability