# TASK-20250121-01 - Add Cloud Storage Support for Artifacts
Status: BACKLOG
Priority: HIGH
Assignee: TBD
Created: 2025-01-21
Updated: 2025-01-21

## User Story
As a DevOps engineer deploying Praxis as a SaaS
I want artifacts to be automatically saved to cloud storage (S3, GCS, Azure)
So that I can avoid local storage limitations, enable easy sharing, and prepare for scalable deployments

## Acceptance Criteria
- [ ] Artifacts can be saved to AWS S3, Google Cloud Storage, and Azure Blob Storage
- [ ] Configuration via .env file with intuitive variable names
- [ ] Zero code changes required in existing plugins
- [ ] Local storage works as fallback when cloud fails
- [ ] Failed uploads retry asynchronously without blocking pipeline
- [ ] Support for hybrid mode (save both local and cloud)
- [ ] Support for multi-cloud (save to multiple providers)
- [ ] IAM role authentication supported (no hardcoded keys)
- [ ] Secure by default - private buckets, encrypted transfer
- [ ] Meaningful error messages for common misconfigurations
- [ ] Cloud URLs accessible via new artifact manager methods
- [ ] Performance impact < 10% for small files (< 10MB)
- [ ] Large file uploads don't block pipeline execution

## Testing & Validation Steps

### Unit Tests
- [ ] Test each storage backend in isolation (local, S3, GCS, Azure)
- [ ] Test configuration parsing and validation
- [ ] Test fallback behavior when cloud fails
- [ ] Test retry mechanism with exponential backoff
- [ ] Test concurrent uploads don't interfere
- [ ] Test URL generation (signed and public)
- [ ] Test hybrid mode saves to all configured backends
- [ ] Test error handling for common failures (auth, network, permissions)

### Integration Tests
- [ ] Full pipeline run with S3 storage enabled
- [ ] Pipeline continues when S3 temporarily unavailable
- [ ] Multiple concurrent pipelines don't conflict
- [ ] Large file upload (1GB+) doesn't timeout
- [ ] Cross-region upload works correctly
- [ ] CDN URL generation works when configured

### Manual Testing Checklist
- [ ] Configure S3 with minimal .env settings
- [ ] Run existing pipeline - artifacts appear in S3
- [ ] Disconnect network mid-upload - pipeline continues
- [ ] Configure invalid credentials - clear error message
- [ ] Configure non-existent bucket - helpful error
- [ ] View artifacts via generated S3 URLs
- [ ] Test with corporate proxy settings

### Performance Criteria
- [ ] Small files (< 1MB) upload adds < 100ms overhead
- [ ] Large files upload asynchronously without blocking
- [ ] Memory usage stays constant during uploads
- [ ] Network failures don't cause memory leaks
- [ ] Retry attempts don't accumulate unbounded

### Security Considerations
- [ ] No credentials logged or exposed in errors
- [ ] All uploads use HTTPS/TLS
- [ ] IAM role authentication preferred over keys
- [ ] Support for customer-managed encryption keys
- [ ] Bucket policies enforce private by default
- [ ] Signed URLs expire after configurable time

## Behavioral Contract

### Configuration Interface
```python
# .env configuration variables
ARTIFACT_STORAGE_MODE=hybrid          # local | cloud | hybrid
ARTIFACT_STORAGE_BACKENDS=s3,local    # Comma-separated list
ARTIFACT_LOCAL_PATH=./artifacts       # Keep existing behavior

# S3 Configuration
ARTIFACT_S3_BUCKET=my-bucket
ARTIFACT_S3_PREFIX=praxis/            # Optional prefix
ARTIFACT_S3_REGION=us-east-1          # Optional, defaults to AWS_REGION
ARTIFACT_S3_ENDPOINT_URL=             # Optional, for S3-compatible services
ARTIFACT_S3_PUBLIC_URL_EXPIRY=3600    # Signed URL expiry in seconds

# GCS Configuration  
ARTIFACT_GCS_BUCKET=my-gcs-bucket
ARTIFACT_GCS_PREFIX=praxis/
ARTIFACT_GCS_PROJECT_ID=              # Optional, uses default from environment

# Azure Configuration
ARTIFACT_AZURE_CONTAINER=my-container
ARTIFACT_AZURE_PREFIX=praxis/
ARTIFACT_AZURE_STORAGE_ACCOUNT=       # Required for Azure

# Behavior Configuration
ARTIFACT_UPLOAD_TIMEOUT=300           # Timeout per file in seconds
ARTIFACT_UPLOAD_RETRY_COUNT=3         # Number of retry attempts
ARTIFACT_UPLOAD_RETRY_DELAY=1         # Initial retry delay in seconds
ARTIFACT_COMPRESSION_ENABLED=false    # Compress before upload
ARTIFACT_COMPRESSION_MIN_SIZE=1048576 # Min size for compression (1MB)
```

### Storage Backend Interface
```python
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from pathlib import Path

class StorageBackend(ABC):
    """Abstract base class for storage backends."""
    
    @abstractmethod
    async def save(
        self, 
        key: str, 
        content: Union[str, bytes], 
        metadata: Optional[Dict[str, str]] = None,
        content_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """Save content and return storage metadata including URL."""
        pass
    
    @abstractmethod
    async def read(self, key: str) -> bytes:
        """Read content from storage."""
        pass
    
    @abstractmethod
    async def exists(self, key: str) -> bool:
        """Check if artifact exists."""
        pass
    
    @abstractmethod
    async def delete(self, key: str) -> bool:
        """Delete artifact from storage."""
        pass
    
    @abstractmethod
    async def list(self, prefix: str) -> List[str]:
        """List all keys with given prefix."""
        pass
    
    @abstractmethod
    async def get_url(
        self, 
        key: str, 
        expires_in: Optional[int] = None,
        public: bool = False
    ) -> str:
        """Get URL to access artifact."""
        pass
```

### ArtifactManager API Changes
```python
# New methods to add to ArtifactManager
class ArtifactManager:
    # Existing methods remain unchanged
    
    async def get_artifact_url(
        self,
        task_id: str,
        filename: str,
        subdir: Optional[str] = None,
        expires_in: Optional[int] = None,
        public: bool = False,
        storage_backend: Optional[str] = None
    ) -> str:
        """Get URL to access artifact from storage."""
        pass
    
    async def get_artifact_metadata(
        self,
        task_id: str,
        filename: str,
        subdir: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get metadata about artifact including all storage locations."""
        pass
    
    def get_storage_backends(self) -> List[str]:
        """Get list of configured storage backend names."""
        pass
```

### State Transitions
1. Pipeline saves artifact → ArtifactManager receives save request
2. Save to local storage (existing behavior) → Success/Failure
3. If cloud storage configured → Queue upload task
4. Upload task executes → Success/Retry/Failure
5. On success → Update metadata with cloud URL
6. On failure → Log warning, keep local copy
7. On retry → Exponential backoff up to max retries

### Integration Points
- `PipelineContext.save_artifact()` - No changes needed
- `ArtifactManager.save_artifact()` - Intercept to add cloud upload
- `ArtifactCommandHandler` - Add middleware for cloud operations
- New `StorageBackendManager` - Manages multiple backends
- New `UploadQueue` - Handles async uploads with retries

## Parent/Sub Tasks
Sub Tasks:
1. TASK-20250121-02: Create Storage Backend abstraction and local implementation
2. TASK-20250121-03: Implement S3 storage backend
3. TASK-20250121-04: Implement configuration system via environment variables
4. TASK-20250121-05: Add async upload queue with retry logic
5. TASK-20250121-06: Update ArtifactManager with new API methods
6. TASK-20250121-07: Add middleware to ArtifactCommandHandler
7. TASK-20250121-08: Implement GCS storage backend
8. TASK-20250121-09: Implement Azure storage backend
9. TASK-20250121-10: Add comprehensive test suite
10. TASK-20250121-11: Update documentation and examples

Dependencies:
- Existing artifact system must remain functional during development
- Need to evaluate Python SDK dependencies (boto3, google-cloud-storage, azure-storage-blob)

## Cross-Task Validation
- This task must not break any existing artifact functionality
- All existing tests must continue to pass
- Pipeline execution performance must not degrade significantly
- Memory usage must remain stable under load
- Error handling must not leak sensitive information

## Implementation Details

### Files to Create

1. **src/core/storage/__init__.py**
   - Export public API

2. **src/core/storage/backends/base.py**
   ```python
   # StorageBackend abstract base class
   # StorageConfig base configuration class
   # StorageError exception hierarchy
   ```

3. **src/core/storage/backends/local.py**
   ```python
   # LocalStorageBackend - wraps existing file operations
   # Maintains backward compatibility
   ```

4. **src/core/storage/backends/s3.py**
   ```python
   # S3StorageBackend - AWS S3 implementation
   # Handles authentication (IAM roles, credentials)
   # Implements multipart upload for large files
   # Generates signed URLs
   ```

5. **src/core/storage/backends/gcs.py**
   ```python
   # GCSStorageBackend - Google Cloud Storage
   # Similar structure to S3
   ```

6. **src/core/storage/backends/azure.py**
   ```python
   # AzureStorageBackend - Azure Blob Storage
   # Similar structure to S3
   ```

7. **src/core/storage/manager.py**
   ```python
   # StorageBackendManager - manages multiple backends
   # Routes operations based on configuration
   # Handles fallback logic
   ```

8. **src/core/storage/upload_queue.py**
   ```python
   # UploadQueue - async task queue for uploads
   # Retry logic with exponential backoff
   # Progress tracking
   # Graceful shutdown
   ```

9. **src/core/storage/config.py**
   ```python
   # Configuration parsing from environment
   # Validation of settings
   # Default values
   ```

### Files to Modify

1. **src/core/artifact_manager.py**
   - Add storage_manager as dependency
   - Add new public methods (get_artifact_url, get_artifact_metadata)
   - Modify save_artifact to trigger cloud uploads
   - Update command metadata with storage locations

2. **src/core/artifacts/handler.py**
   - Add CloudStorageMiddleware to middleware stack
   - Middleware intercepts SAVE operations
   - Queues upload tasks after local save

3. **src/core/artifacts/commands.py**
   - Add storage_metadata field to ArtifactCommand
   - Track upload status and URLs

4. **src/core/dependency_container.py**
   - Add storage_manager initialization
   - Wire up configuration

5. **pyproject.toml**
   - Add optional dependencies:
     ```toml
     [tool.poetry.extras]
     s3 = ["boto3>=1.26.0"]
     gcs = ["google-cloud-storage>=2.10.0"]  
     azure = ["azure-storage-blob>=12.19.0"]
     cloud = ["boto3>=1.26.0", "google-cloud-storage>=2.10.0", "azure-storage-blob>=12.19.0"]
     ```

6. **.env.example**
   - Add all new configuration variables with examples
   - Clear documentation of each setting

### Implementation Order

1. **Phase 1: Foundation (2-3 days)**
   - Create storage backend abstraction
   - Implement local storage backend
   - Add configuration system
   - Ensure zero impact on existing functionality

2. **Phase 2: S3 Implementation (3-4 days)**
   - Implement S3 backend with basic upload/download
   - Add IAM role support
   - Implement signed URL generation
   - Add comprehensive error handling

3. **Phase 3: Async Upload Queue (2-3 days)**
   - Create upload queue with worker pool
   - Implement retry logic
   - Add progress tracking
   - Ensure graceful shutdown

4. **Phase 4: Integration (2-3 days)**
   - Wire up storage manager to artifact manager
   - Add middleware to command handler
   - Update artifact metadata tracking
   - Test end-to-end with real pipelines

5. **Phase 5: Additional Backends (3-4 days)**
   - Implement GCS backend
   - Implement Azure backend
   - Test multi-cloud scenarios

6. **Phase 6: Polish & Documentation (2-3 days)**
   - Performance optimization
   - Comprehensive testing
   - Documentation and examples
   - Error message improvements

### Error Handling Strategy

1. **Configuration Errors**
   - Missing required settings → Clear error with example
   - Invalid credentials → Suggest IAM role or check permissions
   - Non-existent bucket → Offer to create or verify name

2. **Runtime Errors**
   - Network timeout → Retry with backoff
   - Permission denied → Log details, fall back to local
   - Quota exceeded → Warn and continue with local only
   - Service unavailable → Circuit breaker pattern

3. **Data Integrity**
   - Calculate checksums before upload
   - Verify after upload completes
   - Store checksum in metadata
   - Support resume for large files

### Monitoring & Observability

1. **Metrics to Track**
   - Upload success/failure rates per backend
   - Upload duration by file size
   - Retry attempt counts
   - Queue depth and processing time
   - Storage costs estimates

2. **Logging Standards**
   - INFO: Successful uploads with duration
   - WARN: Retryable failures
   - ERROR: Non-retryable failures
   - DEBUG: Detailed operation steps
   - Never log credentials or full URLs

### Security Implementation

1. **Credential Management**
   - Prefer IAM roles over credentials
   - Support credential chain (env, file, IAM)
   - Validate minimum required permissions
   - Rotate credentials without restart

2. **Data Protection**
   - Use TLS for all transfers
   - Support customer-managed keys
   - Enable server-side encryption
   - Implement object lifecycle policies

3. **Access Control**
   - Default to private objects
   - Signed URLs with expiration
   - Support for bucket policies
   - Audit trail via cloud provider

## Success Metrics
- Zero existing tests fail
- Setup time < 5 minutes for basic S3
- Upload reliability > 99.9%
- Performance overhead < 10% for typical workloads
- Developer satisfaction: "damn that was easy"

## Notes
- This feature is anticipatory for SaaS deployment
- Must maintain excellent developer experience
- Security is paramount - fail secure
- Consider future needs: CDN, replication, compliance