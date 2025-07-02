# TASK-20250121-06 - Update ArtifactManager with New API Methods
Status: BACKLOG
Priority: HIGH
Assignee: TBD
Created: 2025-01-21
Updated: 2025-01-21

## User Story
As a developer using artifacts
I want to get cloud storage URLs and metadata
So that I can share artifacts and understand where they're stored

## Acceptance Criteria
- [ ] New get_artifact_url() method returns appropriate URLs
- [ ] URL generation works for all storage backends
- [ ] Signed URLs have configurable expiration
- [ ] get_artifact_metadata() includes all storage locations
- [ ] get_storage_backends() lists configured backends
- [ ] Methods work seamlessly with hybrid storage
- [ ] Backward compatibility maintained for existing code
- [ ] Clear documentation for new methods
- [ ] Appropriate error handling for missing artifacts
- [ ] URLs are cached to avoid repeated generation

## Gherkin Scenarios
```gherkin
Feature: ArtifactManager Extended API

Scenario: Get S3 signed URL
  Given an artifact exists in S3
  When I call get_artifact_url with 1 hour expiration
  Then I receive a signed HTTPS URL
  And the URL is valid for 1 hour
  And accessing the URL downloads the artifact

Scenario: Get local file URL
  Given an artifact exists only locally
  When I call get_artifact_url
  Then I receive a file:// URL
  And the URL points to the correct local path

Scenario: Get metadata for hybrid storage
  Given an artifact saved to local and S3
  When I call get_artifact_metadata
  Then metadata includes local path
  And metadata includes S3 location
  And metadata includes upload timestamps
  And metadata includes file size and checksums

Scenario: Handle missing artifact
  Given no artifact exists for the requested key
  When I call get_artifact_url
  Then StorageNotFoundError is raised
  And error message is descriptive

Scenario: List available backends
  Given hybrid mode with local, S3, and GCS
  When I call get_storage_backends
  Then it returns ["local", "s3", "gcs"]
  And order matches configuration
```

## Testing & Validation Steps

### Unit Tests
- [ ] Test URL generation for each backend type
- [ ] Test metadata aggregation from multiple sources
- [ ] Test error handling for missing artifacts
- [ ] Test URL caching behavior
- [ ] Test expiration parameter handling
- [ ] Test backend listing with various configs
- [ ] Test public vs private URL generation

### Integration Tests
- [ ] Generated S3 URLs actually work
- [ ] Metadata matches actual stored artifacts
- [ ] URLs work with corporate proxies
- [ ] Large file URLs don't timeout

### Performance Tests
- [ ] URL generation is fast (< 100ms)
- [ ] Metadata queries don't scan all files
- [ ] Caching reduces repeated AWS API calls

## Behavioral Contract

### Extended ArtifactManager API
```python
# Additions to src/core/artifact_manager.py

from typing import Dict, Any, List, Optional, Union
from datetime import datetime
import asyncio
from functools import lru_cache

class ArtifactManager:
    """Extended with cloud storage support."""
    
    def __init__(
        self,
        base_dir: str,
        container: Optional["DependencyContainer"] = None,
        storage_manager: Optional["StorageManager"] = None,
    ):
        """Initialize with optional storage manager."""
        # Existing initialization...
        self.storage_manager = storage_manager
        self._url_cache: Dict[str, Tuple[str, datetime]] = {}
        self._url_cache_ttl = 300  # 5 minutes
    
    async def get_artifact_url(
        self,
        task_id: str,
        filename: str,
        subdir: Optional[str] = None,
        expires_in: Optional[int] = None,
        public: bool = False,
        storage_backend: Optional[str] = None,
        force_refresh: bool = False,
    ) -> str:
        """
        Get URL to access artifact from storage.
        
        Args:
            task_id: Task ID that created the artifact
            filename: Artifact filename
            subdir: Optional subdirectory
            expires_in: URL expiration in seconds (for signed URLs)
            public: Whether to return public URL if available
            storage_backend: Specific backend to use (default: primary)
            force_refresh: Bypass URL cache
            
        Returns:
            URL string (https://, file://, etc.)
            
        Raises:
            StorageNotFoundError: If artifact doesn't exist
            StorageError: If URL generation fails
        """
        # Build cache key
        cache_key = f"{task_id}:{filename}:{subdir}:{storage_backend}:{public}"
        
        # Check cache unless forced refresh
        if not force_refresh and cache_key in self._url_cache:
            url, cached_at = self._url_cache[cache_key]
            if (datetime.utcnow() - cached_at).total_seconds() < self._url_cache_ttl:
                logger.debug(f"Returning cached URL for {filename}")
                return url
        
        # Construct artifact key
        if subdir:
            key = f"{task_id}/{subdir}/{filename}"
        else:
            key = f"{task_id}/{filename}"
        
        # If no storage manager, return local file URL
        if not self.storage_manager:
            local_path = self.get_artifact_path(task_id, filename, subdir)
            if not await self._async_path_exists(local_path):
                raise StorageNotFoundError(
                    f"Artifact not found: {filename} in task {task_id}"
                )
            url = local_path.as_uri()
            self._url_cache[cache_key] = (url, datetime.utcnow())
            return url
        
        # Determine which backend to use
        if storage_backend:
            # Use specific backend
            backend = self.storage_manager.get_backend(storage_backend)
        else:
            # Use primary backend (first non-local in cloud/hybrid mode)
            backends = self.storage_manager.get_all_backends()
            
            # Prefer cloud backends for URL generation
            for backend in backends:
                if backend.backend_type != "local":
                    break
            else:
                # All backends are local
                backend = backends[0] if backends else None
        
        if not backend:
            raise StorageError("No storage backend available")
        
        # Check if artifact exists in this backend
        if not await backend.exists(key):
            # Try other backends
            for other_backend in self.storage_manager.get_all_backends():
                if other_backend != backend and await other_backend.exists(key):
                    backend = other_backend
                    break
            else:
                raise StorageNotFoundError(
                    f"Artifact not found in any backend: {filename} in task {task_id}"
                )
        
        # Generate URL
        try:
            url = await backend.get_url(key, expires_in=expires_in, public=public)
            
            # Cache the URL
            self._url_cache[cache_key] = (url, datetime.utcnow())
            
            logger.info(
                f"Generated {backend.backend_type} URL for {filename}: "
                f"{'public' if public else 'signed'}, "
                f"expires_in={expires_in or 'default'}"
            )
            
            return url
            
        except Exception as e:
            raise StorageError(f"Failed to generate URL: {e}")
    
    async def get_artifact_metadata(
        self,
        task_id: str,
        filename: str,
        subdir: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Get metadata about artifact including all storage locations.
        
        Args:
            task_id: Task ID that created the artifact
            filename: Artifact filename
            subdir: Optional subdirectory
            
        Returns:
            Dict containing:
            - size: File size in bytes
            - created_at: Creation timestamp
            - storage_locations: Dict of backend -> location info
            - checksums: Available checksums (md5, sha256, etc.)
            - content_type: MIME type
            
        Raises:
            StorageNotFoundError: If artifact doesn't exist anywhere
        """
        # Construct artifact key
        if subdir:
            key = f"{task_id}/{subdir}/{filename}"
        else:
            key = f"{task_id}/{filename}"
        
        metadata = {
            "task_id": task_id,
            "filename": filename,
            "subdir": subdir,
            "storage_locations": {},
            "checksums": {},
        }
        
        found = False
        
        # Check local storage
        local_path = self.get_artifact_path(task_id, filename, subdir)
        if await self._async_path_exists(local_path):
            found = True
            stat = await self._async_stat(local_path)
            metadata["size"] = stat.st_size
            metadata["created_at"] = datetime.fromtimestamp(stat.st_ctime).isoformat()
            metadata["modified_at"] = datetime.fromtimestamp(stat.st_mtime).isoformat()
            metadata["storage_locations"]["local"] = {
                "path": str(local_path),
                "size": stat.st_size,
            }
        
        # Check cloud storage
        if self.storage_manager:
            for backend in self.storage_manager.get_all_backends():
                try:
                    if await backend.exists(key):
                        found = True
                        backend_meta = await backend.get_metadata(key)
                        
                        metadata["storage_locations"][backend.backend_type] = {
                            "key": key,
                            "size": backend_meta.get("size"),
                            "last_modified": backend_meta.get("last_modified"),
                            "etag": backend_meta.get("etag"),
                            **backend_meta,
                        }
                        
                        # Aggregate metadata
                        if "size" not in metadata and "size" in backend_meta:
                            metadata["size"] = backend_meta["size"]
                        
                        if "content_type" not in metadata and "content_type" in backend_meta:
                            metadata["content_type"] = backend_meta["content_type"]
                        
                        if "etag" in backend_meta:
                            metadata["checksums"]["etag"] = backend_meta["etag"]
                        
                except Exception as e:
                    logger.warning(
                        f"Failed to get metadata from {backend.backend_type}: {e}"
                    )
        
        if not found:
            raise StorageNotFoundError(
                f"Artifact not found: {filename} in task {task_id}"
            )
        
        # Get artifact command history if available
        commands = self.get_task_artifacts(task_id)
        for cmd in commands:
            if cmd.filename == filename and cmd.subdir == subdir:
                metadata["command_history"] = {
                    "operation": cmd.operation.value,
                    "timestamp": cmd.timestamp.isoformat(),
                    "status": cmd.status.value,
                }
                break
        
        return metadata
    
    def get_storage_backends(self) -> List[str]:
        """
        Get list of configured storage backend names.
        
        Returns:
            List of backend names (e.g., ["local", "s3", "gcs"])
        """
        if not self.storage_manager:
            return ["local"]
        
        return [
            backend.backend_type
            for backend in self.storage_manager.get_all_backends()
        ]
    
    async def _async_stat(self, path: Path) -> os.stat_result:
        """Get file stats without blocking event loop."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, path.stat)
    
    def clear_url_cache(self) -> None:
        """Clear the URL cache."""
        self._url_cache.clear()
        logger.debug("Cleared URL cache")
    
    # Synchronous versions for backward compatibility
    def get_artifact_url_sync(
        self,
        task_id: str,
        filename: str,
        subdir: Optional[str] = None,
        expires_in: Optional[int] = None,
        public: bool = False,
        storage_backend: Optional[str] = None,
    ) -> str:
        """Synchronous version of get_artifact_url."""
        return asyncio.run(
            self.get_artifact_url(
                task_id, filename, subdir, expires_in, public, storage_backend
            )
        )
    
    def get_artifact_metadata_sync(
        self,
        task_id: str,
        filename: str,
        subdir: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Synchronous version of get_artifact_metadata."""
        return asyncio.run(
            self.get_artifact_metadata(task_id, filename, subdir)
        )
```

### Context Integration
```python
# Additions to src/core/context.py

class PipelineContext:
    """Extended with URL generation methods."""
    
    async def get_artifact_url(
        self,
        filename: str,
        subdir: Optional[str] = None,
        expires_in: Optional[int] = None,
        public: bool = False,
    ) -> str:
        """
        Get URL for an artifact saved in this context.
        
        Convenience method that uses the current task_id.
        """
        return await self.artifact_manager.get_artifact_url(
            self.task_id,
            filename,
            subdir,
            expires_in,
            public,
        )
    
    async def get_artifact_metadata(
        self,
        filename: str,
        subdir: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Get metadata for an artifact saved in this context.
        
        Convenience method that uses the current task_id.
        """
        return await self.artifact_manager.get_artifact_metadata(
            self.task_id,
            filename,
            subdir,
        )
```

## Parent/Sub Tasks
- Parent Task: TASK-20250121-01 (Add Cloud Storage Support for Artifacts)
- Dependencies:
  - TASK-20250121-02 (Storage Backend Abstraction)
  - TASK-20250121-03 (S3 Storage Backend)
  - TASK-20250121-05 (Async Upload Queue)

## Cross-Task Validation
- Methods must work with all storage backends
- Must handle async operations properly
- URL generation must respect backend capabilities
- Metadata format must be consistent across backends

## Implementation Details

### Files to Modify

1. **src/core/artifact_manager.py**
   - Add storage_manager parameter to __init__
   - Add new methods as shown above
   - Add URL caching mechanism
   - Maintain backward compatibility

2. **src/core/context.py**
   - Add convenience methods for URL and metadata
   - These delegate to artifact_manager

3. **src/core/dependency_container.py**
   - Pass storage_manager to ArtifactManager:
   ```python
   def _init_artifact_manager(self) -> ArtifactManager:
       """Initialize artifact manager with storage support."""
       storage_manager = self.get_storage_manager() if hasattr(self, 'get_storage_manager') else None
       return ArtifactManager(
           base_dir=self.config.artifact_dir,
           container=self,
           storage_manager=storage_manager,
       )
   ```

4. **tests/test_artifact_manager_extended.py**
   - New test file for extended functionality
   - Mock storage backends for unit tests
   - Integration tests with real backends

### Testing Strategy

```python
# tests/test_artifact_manager_extended.py

@pytest.mark.asyncio
class TestArtifactManagerExtended:
    """Test extended artifact manager functionality."""
    
    async def test_get_url_local_only(self, tmp_path):
        """Test URL generation with local storage only."""
        manager = ArtifactManager(str(tmp_path))
        
        # Save artifact locally
        await manager.save_artifact("task-123", "test.txt", "content")
        
        # Get URL
        url = await manager.get_artifact_url("task-123", "test.txt")
        
        assert url.startswith("file://")
        assert "task-123/test.txt" in url
    
    async def test_get_url_s3(self, tmp_path, mock_storage_manager):
        """Test URL generation with S3 backend."""
        manager = ArtifactManager(
            str(tmp_path),
            storage_manager=mock_storage_manager
        )
        
        # Mock S3 backend
        s3_backend = MagicMock()
        s3_backend.backend_type = "s3"
        s3_backend.exists = AsyncMock(return_value=True)
        s3_backend.get_url = AsyncMock(
            return_value="https://bucket.s3.amazonaws.com/task-123/test.txt?..."
        )
        
        mock_storage_manager.get_all_backends.return_value = [s3_backend]
        mock_storage_manager.get_backend.return_value = s3_backend
        
        # Get URL
        url = await manager.get_artifact_url(
            "task-123",
            "test.txt",
            expires_in=3600
        )
        
        assert url.startswith("https://")
        s3_backend.get_url.assert_called_once_with(
            "task-123/test.txt",
            expires_in=3600,
            public=False
        )
    
    async def test_get_metadata_hybrid(self, tmp_path, mock_storage_manager):
        """Test metadata aggregation from multiple backends."""
        manager = ArtifactManager(
            str(tmp_path),
            storage_manager=mock_storage_manager
        )
        
        # Save locally first
        await manager.save_artifact("task-123", "test.txt", "content")
        
        # Mock S3 backend with metadata
        s3_backend = MagicMock()
        s3_backend.backend_type = "s3"
        s3_backend.exists = AsyncMock(return_value=True)
        s3_backend.get_metadata = AsyncMock(return_value={
            "size": 7,
            "last_modified": "2024-01-20T10:00:00Z",
            "etag": "abc123",
            "content_type": "text/plain",
        })
        
        mock_storage_manager.get_all_backends.return_value = [s3_backend]
        
        # Get metadata
        metadata = await manager.get_artifact_metadata("task-123", "test.txt")
        
        # Should have both local and S3 locations
        assert "local" in metadata["storage_locations"]
        assert "s3" in metadata["storage_locations"]
        assert metadata["size"] == 7
        assert metadata["checksums"]["etag"] == "abc123"
    
    async def test_url_caching(self, tmp_path, mock_storage_manager):
        """Test URL caching behavior."""
        manager = ArtifactManager(
            str(tmp_path),
            storage_manager=mock_storage_manager
        )
        
        # Mock backend
        backend = MagicMock()
        backend.backend_type = "s3"
        backend.exists = AsyncMock(return_value=True)
        backend.get_url = AsyncMock(return_value="https://example.com/file")
        
        mock_storage_manager.get_all_backends.return_value = [backend]
        
        # First call
        url1 = await manager.get_artifact_url("task-123", "test.txt")
        assert backend.get_url.call_count == 1
        
        # Second call should use cache
        url2 = await manager.get_artifact_url("task-123", "test.txt")
        assert url1 == url2
        assert backend.get_url.call_count == 1  # Not called again
        
        # Force refresh
        url3 = await manager.get_artifact_url(
            "task-123",
            "test.txt",
            force_refresh=True
        )
        assert backend.get_url.call_count == 2
    
    async def test_missing_artifact_error(self, tmp_path, mock_storage_manager):
        """Test error handling for missing artifacts."""
        manager = ArtifactManager(
            str(tmp_path),
            storage_manager=mock_storage_manager
        )
        
        # Mock backend that doesn't have the file
        backend = MagicMock()
        backend.exists = AsyncMock(return_value=False)
        mock_storage_manager.get_all_backends.return_value = [backend]
        
        with pytest.raises(StorageNotFoundError) as exc:
            await manager.get_artifact_url("task-123", "missing.txt")
        
        assert "not found" in str(exc.value)
        assert "task-123" in str(exc.value)
    
    def test_list_backends(self, tmp_path, mock_storage_manager):
        """Test listing storage backends."""
        # Local only
        manager = ArtifactManager(str(tmp_path))
        assert manager.get_storage_backends() == ["local"]
        
        # With storage manager
        manager = ArtifactManager(
            str(tmp_path),
            storage_manager=mock_storage_manager
        )
        
        backend1 = MagicMock()
        backend1.backend_type = "local"
        backend2 = MagicMock()
        backend2.backend_type = "s3"
        
        mock_storage_manager.get_all_backends.return_value = [backend1, backend2]
        
        assert manager.get_storage_backends() == ["local", "s3"]
```

### Documentation

Add to artifact manager documentation:

```markdown
## Cloud Storage URL Generation

The ArtifactManager now supports generating URLs for artifacts stored in cloud backends:

```python
# Get a signed URL for S3 artifact (expires in 1 hour)
url = await artifact_manager.get_artifact_url(
    task_id="task-123",
    filename="report.pdf",
    expires_in=3600
)

# Get a public URL (if bucket allows)
public_url = await artifact_manager.get_artifact_url(
    task_id="task-123",
    filename="image.png",
    public=True
)

# Get metadata about artifact locations
metadata = await artifact_manager.get_artifact_metadata(
    task_id="task-123",
    filename="data.json"
)
# Returns:
# {
#     "size": 1024,
#     "created_at": "2024-01-20T10:00:00Z",
#     "storage_locations": {
#         "local": {"path": "/artifacts/task-123/data.json"},
#         "s3": {"key": "task-123/data.json", "etag": "abc123"}
#     }
# }
```

URLs are cached for 5 minutes to avoid repeated API calls. Use `force_refresh=True` to bypass the cache.
```

## Notes
- URL generation is a key feature for sharing artifacts
- Caching prevents excessive API calls to cloud providers
- Metadata aggregation helps track artifact locations
- Backward compatibility is critical
- Consider future needs for CDN integration