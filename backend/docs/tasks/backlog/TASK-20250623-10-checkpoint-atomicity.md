# TASK-20250623-10 - Fix Checkpoint Atomicity and I/O Issues
Status: BACKLOG
Priority: CRITICAL
Assignee: TBD
Created: 2025-06-23
Updated: 2025-06-23

## User Story
As a pipeline operator
I want checkpoints to be saved atomically and efficiently
So that I never lose data due to crashes or have corrupted checkpoints

## Problem Statement
**Current Situation**: Multiple critical issues with checkpoint persistence:
1. **Non-atomic writes**: `_save_json_with_lock` writes directly to target file. Process crash = corrupted checkpoint
2. **Blocking async I/O**: Async methods call sync `Path.write_text`, blocking the event loop
3. **No compression**: Large objects (>1MB) stored uncompressed, wasting disk space
4. **No integrity checks**: No checksums or corruption detection when loading
5. **No expiration cleanup**: Expired checkpoints accumulate forever

**Desired Outcome**: Atomic, efficient, reliable checkpoint storage with data integrity guarantees.

**Impact of Not Solving**:
- Data loss from corrupted checkpoints
- Pipeline hangs from blocked event loop
- Disk space exhaustion
- Silent data corruption
- Degraded performance over time

## User Context
**Primary User Persona**:
- Role: DevOps Engineer
- Technical Level: Advanced
- Use Frequency: Monitoring production pipelines
- Key Pain Points: Corrupt checkpoints, lost work, disk full errors

**Secondary Users**:
- Developers debugging checkpoint issues
- System administrators managing storage
- Users whose pipelines fail mysteriously

## Business Requirements
**Strategic Alignment**: Data integrity is fundamental to trust

**Success Metrics**:
- Quantitative: Zero corrupted checkpoints
- Quantitative: 50% reduction in checkpoint size
- Quantitative: <100ms checkpoint write time
- Qualitative: No data loss from crashes

**ROI Justification**:
- Prevents data loss incidents
- Reduces storage costs
- Improves system reliability
- Reduces support burden

## Functional Requirements
**Core Functionality**:
1. Atomic file writes (write + rename)
2. Async I/O without blocking
3. Compression for large objects
4. Integrity verification (checksums)
5. Automatic cleanup of expired checkpoints

**Reliability Journey**:
- Entry Point: Save checkpoint
- Key Actions: Write atomically, verify integrity
- Exit Point: Checkpoint safely persisted

## Technical Context
**Integration Points**:
- File system operations
- AsyncIO event loop
- Compression libraries
- Checksum algorithms
- Artifact storage system

**Data Requirements**:
- JSON checkpoint metadata
- Pickled large objects
- Compression ratios
- Checksum values
- File timestamps

**Performance Expectations**:
- Atomic rename <10ms
- Compression 50-90% for typical data
- Checksum overhead <5%
- No event loop blocking

**Security Requirements**:
- Secure temp file creation
- Permission preservation
- No TOCTOU vulnerabilities

## Constraints & Dependencies
**Technical Constraints**:
- Must work on all file systems
- Python 3.8+ compatibility
- No external C dependencies

**Timeline**: Critical for data integrity

**Dependencies**:
- Checkpoint infrastructure exists
- File system supports atomic rename

**Resource Constraints**: 6-8 hours implementation

## Current Problematic Code

### Issue 1: Non-Atomic Writes
```python
# CURRENT - Data loss risk
async def _save_json_with_lock(self, path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    
    lock_path = path.with_suffix('.lock')
    lock = FileLock(str(lock_path))
    
    with lock:
        # PROBLEM: Direct write - crash = corruption
        path.write_text(json.dumps(data, indent=2))
```

### Issue 2: Blocking Async I/O
```python
# CURRENT - Blocks event loop
async def save_checkpoint(...):
    # These are sync calls in async method!
    path.write_text(json_content)
    large_obj_path.write_bytes(pickle_data)
```

### Issue 3: No Compression
```python
# CURRENT - Wastes space
if size > 1024 * 1024:  # 1MB
    large_obj_path.write_bytes(
        pickle.dumps(value)  # No compression!
    )
```

## Required Implementation

### Step 1: Implement Atomic File Operations

Create atomic write utilities:

```python
# src/core/utils/atomic_file.py

import os
import tempfile
import aiofiles
import asyncio
from pathlib import Path
from typing import Union, Optional
import hashlib
import json

class AtomicFileWriter:
    """Ensures atomic file writes with integrity checks."""
    
    @staticmethod
    async def write_json(
        path: Path,
        data: dict,
        compress: bool = False
    ) -> str:
        """Atomically write JSON with optional compression."""
        content = json.dumps(data, indent=2)
        return await AtomicFileWriter.write_text(path, content, compress)
    
    @staticmethod
    async def write_text(
        path: Path,
        content: str,
        compress: bool = False
    ) -> str:
        """Atomically write text file with checksum."""
        data = content.encode('utf-8')
        
        if compress:
            import gzip
            data = gzip.compress(data, compresslevel=6)
            path = path.with_suffix(path.suffix + '.gz')
        
        return await AtomicFileWriter.write_bytes(path, data)
    
    @staticmethod
    async def write_bytes(
        path: Path,
        data: bytes
    ) -> str:
        """Atomically write binary data with checksum."""
        # Calculate checksum
        checksum = hashlib.sha256(data).hexdigest()
        
        # Ensure parent directory exists
        path.parent.mkdir(parents=True, exist_ok=True)
        
        # Write to temporary file first
        temp_fd, temp_path = tempfile.mkstemp(
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp"
        )
        
        try:
            # Write data asynchronously
            async with aiofiles.open(temp_fd, mode='wb') as f:
                await f.write(data)
                await f.flush()
                await asyncio.get_event_loop().run_in_executor(
                    None, os.fsync, temp_fd
                )
            
            # Atomic rename
            Path(temp_path).rename(path)
            
            # Write checksum file
            checksum_path = path.with_suffix(path.suffix + '.sha256')
            async with aiofiles.open(checksum_path, mode='w') as f:
                await f.write(checksum)
            
            return checksum
            
        except Exception:
            # Clean up temp file on error
            try:
                Path(temp_path).unlink()
            except:
                pass
            raise
    
    @staticmethod
    async def read_bytes(
        path: Path,
        verify_checksum: bool = True
    ) -> bytes:
        """Read file with optional checksum verification."""
        # Read data
        async with aiofiles.open(path, mode='rb') as f:
            data = await f.read()
        
        if verify_checksum:
            # Read expected checksum
            checksum_path = path.with_suffix(path.suffix + '.sha256')
            if checksum_path.exists():
                async with aiofiles.open(checksum_path, mode='r') as f:
                    expected = (await f.read()).strip()
                
                # Verify
                actual = hashlib.sha256(data).hexdigest()
                if actual != expected:
                    raise ValueError(
                        f"Checksum mismatch for {path}: "
                        f"expected {expected}, got {actual}"
                    )
        
        # Handle compression
        if path.suffix == '.gz':
            import gzip
            data = gzip.decompress(data)
        
        return data
    
    @staticmethod
    async def read_json(
        path: Path,
        verify_checksum: bool = True
    ) -> dict:
        """Read JSON file with integrity check."""
        # Try compressed version first
        gz_path = path.with_suffix(path.suffix + '.gz')
        if gz_path.exists():
            path = gz_path
        
        data = await AtomicFileWriter.read_bytes(path, verify_checksum)
        return json.loads(data.decode('utf-8'))
```

### Step 2: Update CheckpointManager

Replace blocking I/O with atomic operations:

```python
# In checkpoint_manager.py

from src.core.utils.atomic_file import AtomicFileWriter
import aiofiles
import gzip
import pickle

class CheckpointManager:
    async def _save_json_with_lock(
        self, 
        path: Path, 
        data: Dict[str, Any]
    ) -> None:
        """Save JSON data atomically with file lock."""
        lock_path = path.with_suffix('.lock')
        lock = FileLock(str(lock_path))
        
        # Use asyncio lock for async operations
        async with self._async_lock:
            with lock:
                # Atomic write with compression for large data
                size = len(json.dumps(data))
                compress = size > 10 * 1024  # Compress if >10KB
                
                await AtomicFileWriter.write_json(
                    path, 
                    data, 
                    compress=compress
                )
    
    async def _save_large_object(
        self,
        base_path: Path,
        key: str,
        obj: Any
    ) -> str:
        """Save large object with compression and checksum."""
        # Pickle object
        data = pickle.dumps(obj, protocol=pickle.HIGHEST_PROTOCOL)
        
        # Always compress large objects
        compressed = gzip.compress(data, compresslevel=6)
        
        # Save size info
        compression_ratio = len(compressed) / len(data)
        logger.info(
            f"Compressed {key}: {len(data):,} → {len(compressed):,} bytes "
            f"({compression_ratio:.1%} ratio)"
        )
        
        # Save atomically
        file_path = base_path / f"{key}.pkl.gz"
        checksum = await AtomicFileWriter.write_bytes(
            file_path,
            compressed
        )
        
        return f"file://{file_path}#checksum={checksum}"
    
    async def _load_large_object(
        self,
        reference: str
    ) -> Any:
        """Load large object with verification."""
        # Parse reference
        if not reference.startswith("file://"):
            raise ValueError(f"Invalid reference: {reference}")
        
        path_str = reference[7:]  # Remove 'file://'
        if '#' in path_str:
            path_str = path_str.split('#')[0]
        
        path = Path(path_str)
        
        # Load with checksum verification
        try:
            data = await AtomicFileWriter.read_bytes(path)
            return pickle.loads(data)
        except Exception as e:
            raise ValueError(
                f"Failed to load large object from {path}: {e}"
            )
```

### Step 3: Add Checkpoint Expiration Cleanup

Implement automatic cleanup:

```python
class CheckpointManager:
    def __init__(
        self, 
        artifact_manager: ArtifactManager,
        cleanup_interval_hours: int = 24
    ):
        super().__init__(artifact_manager)
        self._cleanup_interval = cleanup_interval_hours
        self._cleanup_task = None
        self._start_cleanup_task()
    
    def _start_cleanup_task(self):
        """Start background cleanup task."""
        self._cleanup_task = asyncio.create_task(
            self._cleanup_expired_checkpoints()
        )
    
    async def _cleanup_expired_checkpoints(self):
        """Periodically clean up expired checkpoints."""
        while True:
            try:
                await asyncio.sleep(self._cleanup_interval * 3600)
                
                cleaned = await self._do_cleanup()
                if cleaned > 0:
                    logger.info(f"Cleaned up {cleaned} expired checkpoints")
                    
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Checkpoint cleanup error: {e}")
    
    async def _do_cleanup(self) -> int:
        """Clean up expired checkpoints."""
        cleaned = 0
        checkpoint_dir = self.artifact_manager.get_base_path() / "checkpoints"
        
        if not checkpoint_dir.exists():
            return 0
        
        for task_dir in checkpoint_dir.iterdir():
            if not task_dir.is_dir():
                continue
            
            for checkpoint_file in task_dir.glob("*.json*"):
                try:
                    # Load checkpoint metadata
                    data = await AtomicFileWriter.read_json(
                        checkpoint_file,
                        verify_checksum=False  # Old files might not have checksums
                    )
                    
                    # Check expiration
                    created_at = datetime.fromisoformat(data['created_at'])
                    expires_at = created_at + timedelta(
                        hours=data.get('expires_in_hours', 168)
                    )
                    
                    if datetime.now() > expires_at:
                        # Remove checkpoint and related files
                        checkpoint_file.unlink()
                        
                        # Remove checksum file
                        checksum_file = checkpoint_file.with_suffix(
                            checkpoint_file.suffix + '.sha256'
                        )
                        if checksum_file.exists():
                            checksum_file.unlink()
                        
                        # Remove large object files
                        large_obj_dir = checkpoint_file.parent / "large_objects"
                        if large_obj_dir.exists():
                            shutil.rmtree(large_obj_dir)
                        
                        cleaned += 1
                        
                except Exception as e:
                    logger.warning(
                        f"Error cleaning checkpoint {checkpoint_file}: {e}"
                    )
        
        return cleaned
    
    async def close(self):
        """Clean up resources."""
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
```

### Step 4: Add File System Compatibility

Handle different file systems:

```python
class AtomicFileWriter:
    @staticmethod
    def _supports_atomic_rename(path: Path) -> bool:
        """Check if file system supports atomic rename."""
        # Most Unix file systems support atomic rename
        # Windows has limitations
        import platform
        
        if platform.system() == 'Windows':
            # Windows doesn't guarantee atomic rename
            # Use alternative approach
            return False
        
        # Check if same file system (rename across filesystems isn't atomic)
        try:
            temp_file = path.parent / f".atomic_test_{os.getpid()}"
            temp_file.touch()
            temp_file.rename(path.parent / f".atomic_test2_{os.getpid()}")
            (path.parent / f".atomic_test2_{os.getpid()}").unlink()
            return True
        except:
            return False
    
    @staticmethod
    async def write_bytes_safe(path: Path, data: bytes) -> str:
        """Write with fallback for systems without atomic rename."""
        if AtomicFileWriter._supports_atomic_rename(path):
            return await AtomicFileWriter.write_bytes(path, data)
        else:
            # Fallback: write to .new file, then careful rename
            new_path = path.with_suffix(path.suffix + '.new')
            await AtomicFileWriter.write_bytes(new_path, data)
            
            # Windows-specific atomic-ish rename
            if path.exists():
                backup = path.with_suffix(path.suffix + '.bak')
                path.rename(backup)
                try:
                    new_path.rename(path)
                    backup.unlink()
                except:
                    backup.rename(path)
                    raise
            else:
                new_path.rename(path)
            
            return hashlib.sha256(data).hexdigest()
```

## Testing & Validation Steps

### Unit Tests
- [ ] Test atomic write with simulated crash
- [ ] Test checksum verification
- [ ] Test compression ratios
- [ ] Test async I/O performance
- [ ] Test cleanup logic

### Integration Tests
- [ ] Full checkpoint save/load cycle
- [ ] Concurrent checkpoint operations
- [ ] Corruption recovery
- [ ] Cross-platform compatibility

### Stress Tests
```python
@pytest.mark.asyncio
async def test_atomic_write_under_stress():
    """Test atomic writes don't corrupt under stress."""
    path = tmp_path / "test.json"
    
    async def write_task(n):
        data = {"value": n, "data": "x" * 10000}
        await AtomicFileWriter.write_json(path, data)
    
    # Concurrent writes
    tasks = [write_task(i) for i in range(100)]
    await asyncio.gather(*tasks)
    
    # Verify last write is valid
    data = await AtomicFileWriter.read_json(path)
    assert isinstance(data["value"], int)
    assert 0 <= data["value"] < 100
```

### Manual Testing
- [ ] Kill process during checkpoint save
- [ ] Fill disk during save
- [ ] Corrupt checkpoint file
- [ ] Test on different file systems

## Behavioral Contract
- Writes MUST be atomic (all-or-nothing)
- Async operations MUST NOT block event loop
- Large objects MUST be compressed
- Data integrity MUST be verifiable
- Expired checkpoints MUST be cleaned up
- Cross-platform MUST be supported

## Parent/Sub Tasks
- Parent Task: Checkpoint infrastructure
- Blocks: Production deployment
- Related: Secure deserialization

## Cross-Task Validation
- Must work with existing checkpoint format
- Should improve suspend/resume reliability
- Must maintain backward compatibility
- Should enable future optimizations

## Risk Assessment
**Technical Risks**:
- File system differences
- Performance regression
- Backward compatibility

**Mitigation**:
- Extensive cross-platform testing
- Performance benchmarks
- Migration path for old checkpoints

## Notes
- Consider using dedicated checkpoint storage in future
- Monitor compression ratios in production
- Add metrics for checkpoint operations
- Plan for checkpoint format versioning

## Definition of Done
- [ ] All writes are atomic
- [ ] No event loop blocking
- [ ] Compression reduces size >50%
- [ ] Checksums verify integrity
- [ ] Cleanup runs automatically
- [ ] All tests pass
- [ ] Performance improved
- [ ] Documentation updated