# TASK-20250121-02 - Create Storage Backend Abstraction and Local Implementation
Status: BACKLOG
Priority: HIGH
Assignee: TBD
Created: 2025-01-21
Updated: 2025-01-21

## User Story
As a developer implementing cloud storage
I want a clean abstraction layer for storage operations
So that I can add new storage providers without changing core artifact logic

## Acceptance Criteria
- [ ] StorageBackend protocol defines all required operations
- [ ] LocalStorageBackend implements the protocol using existing file operations
- [ ] Configuration system parses environment variables correctly
- [ ] Storage manager can instantiate backends based on configuration
- [ ] All operations are async to prevent blocking
- [ ] Proper error hierarchy for storage-related errors
- [ ] Type hints and documentation for all public APIs
- [ ] Zero impact on existing artifact functionality

## Gherkin Scenarios
```gherkin
Feature: Storage Backend Abstraction

Scenario: Local storage backend maintains existing behavior
  Given the artifact manager is configured with local storage only
  When a plugin saves an artifact "test.txt"
  Then the file exists at "artifacts/task-123/test.txt"
  And no cloud storage operations are attempted

Scenario: Storage manager creates backends from configuration
  Given the environment variable "ARTIFACT_STORAGE_BACKENDS=local,s3"
  When the storage manager initializes
  Then it creates a LocalStorageBackend instance
  And it creates an S3StorageBackend instance
  And both backends are available for operations

Scenario: Invalid backend configuration shows helpful error
  Given the environment variable "ARTIFACT_STORAGE_BACKENDS=invalid"
  When the storage manager initializes
  Then it raises StorageConfigurationError
  And the error message includes "Unknown storage backend: invalid"
  And the error message includes supported backends list
```

## Testing & Validation Steps

### Unit Tests
- [ ] Test StorageBackend protocol enforcement
- [ ] Test LocalStorageBackend.save with text content
- [ ] Test LocalStorageBackend.save with binary content
- [ ] Test LocalStorageBackend.read returns correct content
- [ ] Test LocalStorageBackend.exists for existing/missing files
- [ ] Test LocalStorageBackend.delete removes files
- [ ] Test LocalStorageBackend.list returns correct paths
- [ ] Test LocalStorageBackend.get_url returns file:// URLs
- [ ] Test configuration parsing with valid settings
- [ ] Test configuration validation catches errors
- [ ] Test storage manager backend creation
- [ ] Test async operations don't block event loop

### Integration Tests
- [ ] LocalStorageBackend works with real filesystem
- [ ] Concurrent operations don't corrupt files
- [ ] Large files are handled efficiently
- [ ] Subdirectories are created as needed
- [ ] File permissions are preserved

### Performance Criteria
- [ ] Async operations use thread pool for I/O
- [ ] No performance regression vs direct file operations
- [ ] Memory usage constant regardless of file size

## Behavioral Contract

### StorageBackend Protocol
```python
from typing import Protocol, Dict, Any, Optional, List, Union
from pathlib import Path

class StorageBackend(Protocol):
    """Protocol defining the interface all storage backends must implement."""
    
    @property
    def backend_type(self) -> str:
        """Return the backend type identifier (e.g., 'local', 's3')."""
        ...
    
    async def save(
        self, 
        key: str, 
        content: Union[str, bytes], 
        metadata: Optional[Dict[str, str]] = None,
        content_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Save content to storage.
        
        Args:
            key: Storage key (path-like string)
            content: Content to save
            metadata: Optional metadata to attach
            content_type: MIME type of content
            
        Returns:
            Dict containing:
            - 'key': The storage key used
            - 'size': Size in bytes
            - 'content_type': MIME type
            - 'etag': Content hash/etag
            - 'metadata': Any backend-specific metadata
            
        Raises:
            StorageError: On any storage operation failure
        """
        ...
    
    async def read(self, key: str) -> bytes:
        """
        Read content from storage.
        
        Args:
            key: Storage key to read
            
        Returns:
            Content as bytes
            
        Raises:
            StorageNotFoundError: If key doesn't exist
            StorageError: On any other failure
        """
        ...
    
    async def exists(self, key: str) -> bool:
        """Check if a key exists in storage."""
        ...
    
    async def delete(self, key: str) -> bool:
        """
        Delete a key from storage.
        
        Returns:
            True if deleted, False if didn't exist
            
        Raises:
            StorageError: On deletion failure
        """
        ...
    
    async def list(self, prefix: str = "") -> List[str]:
        """
        List all keys with given prefix.
        
        Args:
            prefix: Key prefix to filter by
            
        Returns:
            List of matching keys
        """
        ...
    
    async def get_url(
        self, 
        key: str, 
        expires_in: Optional[int] = None,
        public: bool = False
    ) -> str:
        """
        Get URL to access content.
        
        Args:
            key: Storage key
            expires_in: Seconds until URL expires (if supported)
            public: Whether to return public URL (if supported)
            
        Returns:
            URL string (file://, https://, etc.)
        """
        ...
    
    async def get_metadata(self, key: str) -> Dict[str, Any]:
        """
        Get metadata for a key.
        
        Returns:
            Dict containing at least:
            - 'size': File size in bytes
            - 'last_modified': ISO timestamp
            - 'content_type': MIME type
            - Additional backend-specific metadata
        """
        ...
```

### Error Hierarchy
```python
# src/core/storage/exceptions.py

class StorageError(Exception):
    """Base exception for all storage-related errors."""
    pass

class StorageConfigurationError(StorageError):
    """Raised when storage configuration is invalid."""
    pass

class StorageNotFoundError(StorageError):
    """Raised when requested content doesn't exist."""
    pass

class StoragePermissionError(StorageError):
    """Raised when storage operation lacks permissions."""
    pass

class StorageNetworkError(StorageError):
    """Raised on network-related failures."""
    pass

class StorageQuotaError(StorageError):
    """Raised when storage quota is exceeded."""
    pass
```

### Configuration Schema
```python
# src/core/storage/config.py

from dataclasses import dataclass
from typing import List, Optional, Dict, Any
from enum import Enum

class StorageMode(Enum):
    LOCAL = "local"
    CLOUD = "cloud"
    HYBRID = "hybrid"

@dataclass
class StorageConfig:
    """Main storage configuration."""
    mode: StorageMode = StorageMode.LOCAL
    backends: List[str] = field(default_factory=lambda: ["local"])
    local_path: str = "./artifacts"
    upload_timeout: int = 300
    upload_retry_count: int = 3
    upload_retry_delay: float = 1.0
    compression_enabled: bool = False
    compression_min_size: int = 1048576  # 1MB
    
    @classmethod
    def from_env(cls) -> "StorageConfig":
        """Create configuration from environment variables."""
        # Implementation details...

@dataclass 
class LocalStorageConfig:
    """Configuration for local storage backend."""
    base_path: str = "./artifacts"
    create_dirs: bool = True
    dir_permissions: int = 0o755
    file_permissions: int = 0o644
```

## Parent/Sub Tasks
- Parent Task: TASK-20250121-01 (Add Cloud Storage Support for Artifacts)
- Dependencies: None - this is the foundation task

## Cross-Task Validation
- Must not change any existing ArtifactManager behavior
- LocalStorageBackend must produce identical results to current implementation
- All existing tests must pass without modification
- Storage backends must be truly pluggable

## Implementation Details

### File Structure
```
src/core/storage/
├── __init__.py              # Public API exports
├── backends/
│   ├── __init__.py
│   ├── base.py             # StorageBackend protocol
│   └── local.py            # LocalStorageBackend implementation  
├── config.py               # Configuration classes and parsing
├── exceptions.py           # Error hierarchy
└── manager.py              # StorageManager implementation
```

### Detailed Implementation Steps

#### 1. Create src/core/storage/__init__.py
```python
"""Storage backend system for artifacts."""

from .backends.base import StorageBackend
from .backends.local import LocalStorageBackend
from .config import StorageConfig, StorageMode
from .exceptions import (
    StorageError,
    StorageConfigurationError,
    StorageNotFoundError,
    StoragePermissionError,
)
from .manager import StorageManager

__all__ = [
    "StorageBackend",
    "LocalStorageBackend", 
    "StorageConfig",
    "StorageMode",
    "StorageError",
    "StorageConfigurationError",
    "StorageNotFoundError",
    "StoragePermissionError",
    "StorageManager",
]
```

#### 2. Create src/core/storage/backends/base.py
```python
"""Base protocol for storage backends."""

from typing import Protocol, Dict, Any, Optional, List, Union, runtime_checkable

@runtime_checkable
class StorageBackend(Protocol):
    """Protocol defining the interface all storage backends must implement."""
    # Full protocol definition as shown in Behavioral Contract section
```

#### 3. Create src/core/storage/backends/local.py
```python
"""Local filesystem storage backend."""

import asyncio
import hashlib
import mimetypes
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List, Union

from ..exceptions import StorageError, StorageNotFoundError, StoragePermissionError

class LocalStorageBackend:
    """Storage backend using local filesystem."""
    
    def __init__(self, base_path: Union[str, Path], **kwargs):
        """
        Initialize local storage backend.
        
        Args:
            base_path: Base directory for storage
            create_dirs: Whether to create directories automatically
            dir_permissions: Unix permissions for directories
            file_permissions: Unix permissions for files
        """
        self.base_path = Path(base_path).resolve()
        self.create_dirs = kwargs.get('create_dirs', True)
        self.dir_permissions = kwargs.get('dir_permissions', 0o755)
        self.file_permissions = kwargs.get('file_permissions', 0o644)
        
        if self.create_dirs:
            self.base_path.mkdir(parents=True, exist_ok=True)
    
    @property
    def backend_type(self) -> str:
        return "local"
    
    async def save(
        self, 
        key: str, 
        content: Union[str, bytes], 
        metadata: Optional[Dict[str, str]] = None,
        content_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """Save content to local filesystem."""
        path = self.base_path / key
        
        # Run in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None, self._save_sync, path, content, metadata, content_type
        )
    
    def _save_sync(
        self, 
        path: Path, 
        content: Union[str, bytes],
        metadata: Optional[Dict[str, str]],
        content_type: Optional[str]
    ) -> Dict[str, Any]:
        """Synchronous save implementation."""
        try:
            # Create parent directories if needed
            if self.create_dirs:
                path.parent.mkdir(
                    parents=True, 
                    exist_ok=True, 
                    mode=self.dir_permissions
                )
            
            # Convert string to bytes if needed
            if isinstance(content, str):
                content_bytes = content.encode('utf-8')
            else:
                content_bytes = content
            
            # Write file
            path.write_bytes(content_bytes)
            path.chmod(self.file_permissions)
            
            # Calculate hash
            etag = hashlib.md5(content_bytes).hexdigest()
            
            # Detect content type if not provided
            if not content_type:
                content_type = mimetypes.guess_type(str(path))[0] or 'application/octet-stream'
            
            return {
                'key': str(path.relative_to(self.base_path)),
                'size': len(content_bytes),
                'content_type': content_type,
                'etag': etag,
                'metadata': {
                    'storage_backend': 'local',
                    'absolute_path': str(path),
                    **(metadata or {})
                }
            }
            
        except PermissionError as e:
            raise StoragePermissionError(f"Permission denied writing to {path}: {e}")
        except Exception as e:
            raise StorageError(f"Failed to save to {path}: {e}")
    
    # Implement remaining methods following similar patterns...
```

#### 4. Create src/core/storage/config.py
```python
"""Storage configuration management."""

import os
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Dict, Any

from .exceptions import StorageConfigurationError

class StorageMode(Enum):
    """Storage operation mode."""
    LOCAL = "local"
    CLOUD = "cloud" 
    HYBRID = "hybrid"
    
    @classmethod
    def from_string(cls, value: str) -> "StorageMode":
        """Parse from string value."""
        try:
            return cls(value.lower())
        except ValueError:
            valid = ", ".join([m.value for m in cls])
            raise StorageConfigurationError(
                f"Invalid storage mode '{value}'. Valid options: {valid}"
            )

@dataclass
class StorageConfig:
    """Main storage configuration."""
    mode: StorageMode = StorageMode.LOCAL
    backends: List[str] = field(default_factory=lambda: ["local"])
    local_path: str = "./artifacts"
    upload_timeout: int = 300
    upload_retry_count: int = 3
    upload_retry_delay: float = 1.0
    compression_enabled: bool = False
    compression_min_size: int = 1048576  # 1MB
    
    @classmethod
    def from_env(cls) -> "StorageConfig":
        """Create configuration from environment variables."""
        # Parse ARTIFACT_STORAGE_MODE
        mode_str = os.getenv("ARTIFACT_STORAGE_MODE", "local")
        mode = StorageMode.from_string(mode_str)
        
        # Parse ARTIFACT_STORAGE_BACKENDS
        backends_str = os.getenv("ARTIFACT_STORAGE_BACKENDS", "local")
        backends = [b.strip() for b in backends_str.split(",") if b.strip()]
        
        if not backends:
            raise StorageConfigurationError(
                "ARTIFACT_STORAGE_BACKENDS must specify at least one backend"
            )
        
        # Validate backends
        valid_backends = {"local", "s3", "gcs", "azure"}
        invalid = set(backends) - valid_backends
        if invalid:
            raise StorageConfigurationError(
                f"Unknown storage backends: {invalid}. "
                f"Valid options: {sorted(valid_backends)}"
            )
        
        return cls(
            mode=mode,
            backends=backends,
            local_path=os.getenv("ARTIFACT_LOCAL_PATH", "./artifacts"),
            upload_timeout=int(os.getenv("ARTIFACT_UPLOAD_TIMEOUT", "300")),
            upload_retry_count=int(os.getenv("ARTIFACT_UPLOAD_RETRY_COUNT", "3")),
            upload_retry_delay=float(os.getenv("ARTIFACT_UPLOAD_RETRY_DELAY", "1.0")),
            compression_enabled=os.getenv("ARTIFACT_COMPRESSION_ENABLED", "false").lower() == "true",
            compression_min_size=int(os.getenv("ARTIFACT_COMPRESSION_MIN_SIZE", "1048576")),
        )
    
    def get_backend_config(self, backend_type: str) -> Dict[str, Any]:
        """Get configuration for specific backend."""
        if backend_type == "local":
            return {"base_path": self.local_path}
        # Add other backend configs in future tasks
        return {}
```

#### 5. Create src/core/storage/manager.py
```python
"""Storage backend manager."""

import logging
from typing import Dict, List, Optional, Any

from .backends.base import StorageBackend
from .backends.local import LocalStorageBackend
from .config import StorageConfig, StorageMode
from .exceptions import StorageConfigurationError, StorageError

logger = logging.getLogger(__name__)

class StorageManager:
    """Manages multiple storage backends."""
    
    def __init__(self, config: StorageConfig):
        """Initialize storage manager with configuration."""
        self.config = config
        self.backends: Dict[str, StorageBackend] = {}
        self._initialize_backends()
    
    def _initialize_backends(self) -> None:
        """Initialize configured storage backends."""
        for backend_name in self.config.backends:
            try:
                backend = self._create_backend(backend_name)
                self.backends[backend_name] = backend
                logger.info(f"Initialized storage backend: {backend_name}")
            except Exception as e:
                logger.error(f"Failed to initialize backend {backend_name}: {e}")
                if len(self.config.backends) == 1:
                    # If this is the only backend, fail hard
                    raise
                # Otherwise, continue with other backends
    
    def _create_backend(self, backend_type: str) -> StorageBackend:
        """Create a storage backend instance."""
        config = self.config.get_backend_config(backend_type)
        
        if backend_type == "local":
            return LocalStorageBackend(**config)
        # Future: Add other backend types
        else:
            raise StorageConfigurationError(
                f"Backend type '{backend_type}' is not yet implemented"
            )
    
    def get_backend(self, backend_type: Optional[str] = None) -> StorageBackend:
        """Get a specific backend or the primary backend."""
        if backend_type:
            if backend_type not in self.backends:
                raise StorageError(f"Backend '{backend_type}' is not available")
            return self.backends[backend_type]
        
        # Return first configured backend as primary
        if not self.backends:
            raise StorageError("No storage backends available")
        
        return list(self.backends.values())[0]
    
    def get_all_backends(self) -> List[StorageBackend]:
        """Get all initialized backends."""
        return list(self.backends.values())
    
    async def save_to_all(self, key: str, content: Any, **kwargs) -> Dict[str, Dict[str, Any]]:
        """Save to all configured backends (for hybrid mode)."""
        results = {}
        
        for name, backend in self.backends.items():
            try:
                result = await backend.save(key, content, **kwargs)
                results[name] = {"success": True, "result": result}
            except Exception as e:
                logger.error(f"Failed to save to {name} backend: {e}")
                results[name] = {"success": False, "error": str(e)}
        
        return results
```

#### 6. Create tests/test_storage_abstraction.py
```python
"""Tests for storage backend abstraction."""

import asyncio
import pytest
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

from src.core.storage import (
    StorageBackend,
    LocalStorageBackend,
    StorageConfig,
    StorageMode,
    StorageManager,
    StorageError,
    StorageNotFoundError,
)

class TestStorageConfig:
    """Test configuration parsing."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = StorageConfig()
        assert config.mode == StorageMode.LOCAL
        assert config.backends == ["local"]
        assert config.local_path == "./artifacts"
    
    def test_from_env_basic(self):
        """Test parsing from environment variables."""
        with patch.dict(os.environ, {
            "ARTIFACT_STORAGE_MODE": "hybrid",
            "ARTIFACT_STORAGE_BACKENDS": "local,s3",
            "ARTIFACT_LOCAL_PATH": "/tmp/artifacts"
        }):
            config = StorageConfig.from_env()
            assert config.mode == StorageMode.HYBRID
            assert config.backends == ["local", "s3"]
            assert config.local_path == "/tmp/artifacts"
    
    def test_invalid_mode(self):
        """Test invalid storage mode raises error."""
        with patch.dict(os.environ, {"ARTIFACT_STORAGE_MODE": "invalid"}):
            with pytest.raises(StorageConfigurationError) as exc:
                StorageConfig.from_env()
            assert "Invalid storage mode" in str(exc.value)
    
    def test_invalid_backend(self):
        """Test invalid backend raises error."""
        with patch.dict(os.environ, {"ARTIFACT_STORAGE_BACKENDS": "local,invalid"}):
            with pytest.raises(StorageConfigurationError) as exc:
                StorageConfig.from_env()
            assert "Unknown storage backends" in str(exc.value)
            assert "invalid" in str(exc.value)

@pytest.mark.asyncio
class TestLocalStorageBackend:
    """Test local storage backend implementation."""
    
    async def test_save_and_read_text(self, tmp_path):
        """Test saving and reading text content."""
        backend = LocalStorageBackend(tmp_path)
        
        # Save text content
        result = await backend.save("test.txt", "Hello, World!")
        assert result["key"] == "test.txt"
        assert result["size"] == 13
        assert result["content_type"] == "text/plain"
        assert "etag" in result
        
        # Read back
        content = await backend.read("test.txt")
        assert content == b"Hello, World!"
    
    async def test_save_and_read_binary(self, tmp_path):
        """Test saving and reading binary content."""
        backend = LocalStorageBackend(tmp_path)
        binary_data = b"\x00\x01\x02\x03"
        
        result = await backend.save("data.bin", binary_data)
        assert result["size"] == 4
        
        content = await backend.read("data.bin")
        assert content == binary_data
    
    async def test_exists(self, tmp_path):
        """Test checking file existence."""
        backend = LocalStorageBackend(tmp_path)
        
        assert not await backend.exists("missing.txt")
        
        await backend.save("exists.txt", "content")
        assert await backend.exists("exists.txt")
    
    async def test_delete(self, tmp_path):
        """Test deleting files."""
        backend = LocalStorageBackend(tmp_path)
        
        # Delete non-existent file
        assert not await backend.delete("missing.txt")
        
        # Delete existing file
        await backend.save("delete-me.txt", "content")
        assert await backend.exists("delete-me.txt")
        assert await backend.delete("delete-me.txt")
        assert not await backend.exists("delete-me.txt")
    
    async def test_list(self, tmp_path):
        """Test listing files."""
        backend = LocalStorageBackend(tmp_path)
        
        # Empty directory
        assert await backend.list() == []
        
        # Add some files
        await backend.save("file1.txt", "content1")
        await backend.save("dir/file2.txt", "content2")
        await backend.save("dir/file3.txt", "content3")
        
        # List all
        all_files = await backend.list()
        assert len(all_files) == 3
        assert "file1.txt" in all_files
        assert "dir/file2.txt" in all_files
        
        # List with prefix
        dir_files = await backend.list("dir/")
        assert len(dir_files) == 2
        assert all(f.startswith("dir/") for f in dir_files)
    
    async def test_get_url(self, tmp_path):
        """Test URL generation."""
        backend = LocalStorageBackend(tmp_path)
        await backend.save("test.txt", "content")
        
        url = await backend.get_url("test.txt")
        assert url.startswith("file://")
        assert "test.txt" in url
    
    async def test_subdirectory_creation(self, tmp_path):
        """Test automatic subdirectory creation."""
        backend = LocalStorageBackend(tmp_path, create_dirs=True)
        
        # Save to nested path
        await backend.save("a/b/c/deep.txt", "nested content")
        
        # Verify file exists
        assert await backend.exists("a/b/c/deep.txt")
        assert (tmp_path / "a" / "b" / "c" / "deep.txt").exists()
    
    async def test_permission_error(self, tmp_path):
        """Test handling permission errors."""
        backend = LocalStorageBackend(tmp_path)
        
        # Make directory read-only
        (tmp_path / "readonly").mkdir()
        (tmp_path / "readonly").chmod(0o555)
        
        with pytest.raises(StoragePermissionError):
            await backend.save("readonly/forbidden.txt", "content")
    
    async def test_concurrent_operations(self, tmp_path):
        """Test concurrent save operations don't interfere."""
        backend = LocalStorageBackend(tmp_path)
        
        # Save multiple files concurrently
        tasks = [
            backend.save(f"concurrent/{i}.txt", f"content{i}")
            for i in range(10)
        ]
        results = await asyncio.gather(*tasks)
        
        # Verify all succeeded
        assert len(results) == 10
        for i, result in enumerate(results):
            assert result["key"] == f"concurrent/{i}.txt"
        
        # Verify all files exist
        files = await backend.list("concurrent/")
        assert len(files) == 10

class TestStorageManager:
    """Test storage manager functionality."""
    
    def test_initialize_single_backend(self, tmp_path):
        """Test initializing with single backend."""
        config = StorageConfig(
            backends=["local"],
            local_path=str(tmp_path)
        )
        manager = StorageManager(config)
        
        assert len(manager.backends) == 1
        assert "local" in manager.backends
        assert isinstance(manager.backends["local"], LocalStorageBackend)
    
    def test_get_backend(self, tmp_path):
        """Test getting backends."""
        config = StorageConfig(backends=["local"], local_path=str(tmp_path))
        manager = StorageManager(config)
        
        # Get specific backend
        local = manager.get_backend("local")
        assert isinstance(local, LocalStorageBackend)
        
        # Get primary backend
        primary = manager.get_backend()
        assert primary is local
    
    def test_get_missing_backend(self, tmp_path):
        """Test getting non-existent backend."""
        config = StorageConfig(backends=["local"], local_path=str(tmp_path))
        manager = StorageManager(config)
        
        with pytest.raises(StorageError) as exc:
            manager.get_backend("s3")
        assert "not available" in str(exc.value)
    
    @pytest.mark.asyncio
    async def test_save_to_all(self, tmp_path):
        """Test saving to all backends."""
        config = StorageConfig(
            mode=StorageMode.HYBRID,
            backends=["local"],
            local_path=str(tmp_path)
        )
        manager = StorageManager(config)
        
        results = await manager.save_to_all("test.txt", "content")
        
        assert len(results) == 1
        assert results["local"]["success"]
        assert results["local"]["result"]["key"] == "test.txt"
```

### Migration Strategy

Since this is the foundation task, no migration is needed. The LocalStorageBackend will wrap existing file operations to maintain 100% compatibility.

### Rollback Plan

If issues arise:
1. The artifact system continues using direct file operations
2. No configuration changes are needed
3. The storage abstraction can be removed without impact

### Documentation Updates

1. Add docstrings to all public classes and methods
2. Create `docs/storage-backends.md` with:
   - Overview of storage abstraction
   - Configuration examples
   - How to implement new backends
3. Update `.env.example` with new variables (even if not used yet)

## Notes
- This task creates the foundation without changing any existing behavior
- LocalStorageBackend is a wrapper around existing file operations
- The abstraction is designed to be extended in future tasks
- All operations are async to prepare for network-based backends
- Configuration system is built to support future backends without changes