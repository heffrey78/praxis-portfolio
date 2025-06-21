# TASK-20250121-08 - Implement GCS Storage Backend
Status: BACKLOG
Priority: MEDIUM
Assignee: TBD
Created: 2025-01-21
Updated: 2025-01-21

## User Story
As a DevOps engineer using Google Cloud
I want artifacts automatically uploaded to Google Cloud Storage
So that I can leverage existing GCP infrastructure

## Acceptance Criteria
- [ ] GCSStorageBackend implements complete StorageBackend protocol
- [ ] Application Default Credentials (ADC) work without configuration
- [ ] Service account JSON key file authentication supported
- [ ] Generates signed URLs with configurable expiration
- [ ] Handles GCS-specific errors gracefully
- [ ] Supports custom project ID configuration
- [ ] Implements resumable uploads for large files
- [ ] Respects GCS storage classes and lifecycle policies
- [ ] Compatible with Cloud Storage emulator for testing
- [ ] Type hints and comprehensive documentation

## Gherkin Scenarios
```gherkin
Feature: GCS Storage Backend

Scenario: Upload file to GCS
  Given GCS backend configured with bucket "test-bucket"
  When I save a file "test.txt"
  Then the file is uploaded to GCS
  And the response includes GCS metadata
  And the file has correct content type

Scenario: Generate signed URL
  Given a file exists in GCS
  When I request a URL with 2 hour expiration
  Then I receive a signed URL
  And the URL is accessible without authentication
  And the URL expires after 2 hours

Scenario: Application Default Credentials
  Given running on GCP with ADC available
  And no credentials explicitly configured
  When GCS backend initializes
  Then it successfully uses ADC
  And no authentication errors occur

Scenario: Handle bucket permissions error
  Given GCS backend with insufficient permissions
  When I try to save a file
  Then StoragePermissionError is raised
  And error mentions required IAM roles
  And troubleshooting steps are provided
```

## Testing & Validation Steps

### Unit Tests
- [ ] Mock google-cloud-storage client
- [ ] Test successful upload flow
- [ ] Test signed URL generation
- [ ] Test error handling (permissions, not found, etc.)
- [ ] Test metadata operations
- [ ] Test authentication methods
- [ ] Test with Cloud Storage emulator

### Integration Tests
- [ ] Upload/download round trip with real GCS
- [ ] Signed URLs work correctly
- [ ] Cross-project bucket access
- [ ] Different storage classes work
- [ ] Lifecycle policies respected

### Performance Tests
- [ ] Resumable upload for large files
- [ ] Connection pooling efficiency
- [ ] Concurrent operations don't conflict

## Behavioral Contract

### GCSStorageBackend Implementation
```python
# src/core/storage/backends/gcs.py

import asyncio
import hashlib
import mimetypes
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, Optional, List, Union

from google.cloud import storage
from google.cloud.exceptions import NotFound, Forbidden, Conflict
from google.api_core import retry
import google.auth
from google.auth import impersonated_credentials

from ..exceptions import (
    StorageError,
    StorageNotFoundError,
    StoragePermissionError,
    StorageConfigurationError,
)

class GCSStorageBackend:
    """Google Cloud Storage backend implementation."""
    
    # Resumable upload threshold (5MB)
    RESUMABLE_THRESHOLD = 5 * 1024 * 1024
    
    def __init__(
        self,
        bucket: str,
        prefix: str = "",
        project_id: Optional[str] = None,
        credentials_path: Optional[str] = None,
        emulator_host: Optional[str] = None,
        **kwargs
    ):
        """
        Initialize GCS storage backend.
        
        Args:
            bucket: GCS bucket name
            prefix: Optional prefix for all objects
            project_id: GCP project ID (optional, uses default)
            credentials_path: Path to service account JSON (optional)
            emulator_host: Storage emulator host for testing
            storage_class: Storage class (STANDARD, NEARLINE, etc.)
            location: Bucket location if creating
        """
        self.bucket_name = bucket
        self.prefix = prefix.rstrip('/') + '/' if prefix else ''
        self.project_id = project_id
        self.credentials_path = credentials_path
        self.emulator_host = emulator_host
        
        # Initialize client
        self._client = self._create_client()
        
        # Get bucket reference
        self._bucket = self._get_bucket()
    
    def _create_client(self) -> storage.Client:
        """Create GCS client with appropriate credentials."""
        client_kwargs = {}
        
        # Project ID
        if self.project_id:
            client_kwargs['project'] = self.project_id
        
        # Credentials
        if self.credentials_path:
            # Use service account key file
            client_kwargs['credentials'] = self._load_credentials(self.credentials_path)
        # Otherwise uses Application Default Credentials
        
        # Emulator support for testing
        if self.emulator_host:
            # Point to local emulator
            import os
            os.environ['STORAGE_EMULATOR_HOST'] = self.emulator_host
        
        try:
            return storage.Client(**client_kwargs)
        except Exception as e:
            raise StorageConfigurationError(
                f"Failed to create GCS client: {e}\n"
                f"Check your credentials and project configuration."
            )
    
    def _load_credentials(self, path: str):
        """Load credentials from service account JSON."""
        try:
            from google.oauth2 import service_account
            return service_account.Credentials.from_service_account_file(path)
        except Exception as e:
            raise StorageConfigurationError(
                f"Failed to load credentials from {path}: {e}"
            )
    
    def _get_bucket(self) -> storage.Bucket:
        """Get bucket reference, validating access."""
        try:
            bucket = self._client.bucket(self.bucket_name)
            # Verify bucket exists and we have access
            bucket.reload()
            return bucket
        except NotFound:
            raise StorageConfigurationError(
                f"GCS bucket '{self.bucket_name}' not found. "
                f"Create it with: gsutil mb gs://{self.bucket_name}"
            )
        except Forbidden as e:
            raise StoragePermissionError(
                f"Access denied to GCS bucket '{self.bucket_name}'. "
                f"Required IAM roles: Storage Object Admin or Storage Object Creator.\n"
                f"Grant with: gsutil iam ch user:YOUR_ACCOUNT@domain.com:objectAdmin gs://{self.bucket_name}"
            )
        except Exception as e:
            raise StorageError(f"Failed to access GCS bucket: {e}")
    
    @property
    def backend_type(self) -> str:
        return "gcs"
    
    def _make_key(self, key: str) -> str:
        """Combine prefix with key."""
        return f"{self.prefix}{key}" if self.prefix else key
    
    async def save(
        self,
        key: str,
        content: Union[str, bytes],
        metadata: Optional[Dict[str, str]] = None,
        content_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """Save content to GCS."""
        full_key = self._make_key(key)
        
        # Convert string to bytes
        if isinstance(content, str):
            content_bytes = content.encode('utf-8')
        else:
            content_bytes = content
        
        # Detect content type
        if not content_type:
            content_type = mimetypes.guess_type(key)[0] or 'application/octet-stream'
        
        # Run in executor to avoid blocking
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            self._save_sync,
            full_key,
            content_bytes,
            metadata,
            content_type
        )
        
        return {
            'key': key,  # Return original key without prefix
            'size': len(content_bytes),
            'content_type': content_type,
            'etag': result['etag'],
            'metadata': {
                'storage_backend': 'gcs',
                'gcs_bucket': self.bucket_name,
                'gcs_key': full_key,
                'gcs_generation': result.get('generation'),
                'gcs_metageneration': result.get('metageneration'),
                **(metadata or {})
            }
        }
    
    def _save_sync(
        self,
        key: str,
        content: bytes,
        metadata: Optional[Dict[str, str]],
        content_type: str
    ) -> Dict[str, Any]:
        """Synchronous save implementation."""
        blob = self._bucket.blob(key)
        
        # Set metadata
        blob.content_type = content_type
        if metadata:
            blob.metadata = metadata
        
        # Upload with retry
        try:
            # Use resumable upload for large files
            if len(content) > self.RESUMABLE_THRESHOLD:
                blob.upload_from_string(
                    content,
                    content_type=content_type,
                    retry=retry.Retry(deadline=300.0),  # 5 min timeout
                    if_generation_match=0,  # Only create, don't overwrite
                )
            else:
                blob.upload_from_string(
                    content,
                    content_type=content_type,
                    retry=retry.Retry(),
                )
            
            # Get blob info after upload
            blob.reload()
            
            return {
                'etag': blob.etag,
                'generation': blob.generation,
                'metageneration': blob.metageneration,
                'md5_hash': blob.md5_hash,
                'crc32c': blob.crc32c,
            }
            
        except Exception as e:
            self._handle_gcs_error(e, key)
    
    async def read(self, key: str) -> bytes:
        """Read content from GCS."""
        full_key = self._make_key(key)
        
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self._read_sync,
            full_key
        )
    
    def _read_sync(self, key: str) -> bytes:
        """Synchronous read implementation."""
        try:
            blob = self._bucket.blob(key)
            return blob.download_as_bytes(retry=retry.Retry())
        except NotFound:
            raise StorageNotFoundError(f"Object not found in GCS: {key}")
        except Exception as e:
            self._handle_gcs_error(e, key)
    
    async def exists(self, key: str) -> bool:
        """Check if object exists in GCS."""
        full_key = self._make_key(key)
        
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self._bucket.blob(full_key).exists
        )
    
    async def delete(self, key: str) -> bool:
        """Delete object from GCS."""
        full_key = self._make_key(key)
        
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self._delete_sync,
            full_key
        )
    
    def _delete_sync(self, key: str) -> bool:
        """Synchronous delete implementation."""
        try:
            blob = self._bucket.blob(key)
            blob.delete(retry=retry.Retry())
            return True
        except NotFound:
            return False
        except Exception as e:
            self._handle_gcs_error(e, key)
    
    async def list(self, prefix: str = "") -> List[str]:
        """List objects with given prefix."""
        full_prefix = self._make_key(prefix)
        
        loop = asyncio.get_event_loop()
        blobs = await loop.run_in_executor(
            None,
            list,
            self._bucket.list_blobs(prefix=full_prefix)
        )
        
        # Remove base prefix from results
        keys = []
        for blob in blobs:
            key = blob.name
            if self.prefix and key.startswith(self.prefix):
                key = key[len(self.prefix):]
            keys.append(key)
        
        return keys
    
    async def get_url(
        self,
        key: str,
        expires_in: Optional[int] = None,
        public: bool = False
    ) -> str:
        """Generate signed URL for GCS object."""
        full_key = self._make_key(key)
        
        if public:
            # Return public URL (assumes object is publicly accessible)
            return f"https://storage.googleapis.com/{self.bucket_name}/{full_key}"
        
        # Generate signed URL
        expires_in = expires_in or 3600  # Default 1 hour
        
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self._generate_signed_url_sync,
            full_key,
            expires_in
        )
    
    def _generate_signed_url_sync(self, key: str, expires_in: int) -> str:
        """Generate signed URL synchronously."""
        blob = self._bucket.blob(key)
        
        try:
            url = blob.generate_signed_url(
                version="v4",
                expiration=timedelta(seconds=expires_in),
                method="GET",
            )
            return url
        except Exception as e:
            # Signing requires service account credentials
            if "you need a private key" in str(e).lower():
                raise StorageError(
                    "Signed URLs require service account credentials. "
                    "Either use a service account key file or run on GCE/GKE with a service account."
                )
            self._handle_gcs_error(e, key)
    
    async def get_metadata(self, key: str) -> Dict[str, Any]:
        """Get object metadata from GCS."""
        full_key = self._make_key(key)
        
        loop = asyncio.get_event_loop()
        blob = await loop.run_in_executor(
            None,
            self._get_blob_with_metadata,
            full_key
        )
        
        if not blob.exists():
            raise StorageNotFoundError(f"Object not found in GCS: {key}")
        
        return {
            'size': blob.size,
            'last_modified': blob.updated.isoformat() if blob.updated else None,
            'content_type': blob.content_type,
            'etag': blob.etag,
            'md5_hash': blob.md5_hash,
            'crc32c': blob.crc32c,
            'generation': blob.generation,
            'metageneration': blob.metageneration,
            'storage_class': blob.storage_class,
            'gcs_metadata': blob.metadata or {},
        }
    
    def _get_blob_with_metadata(self, key: str) -> storage.Blob:
        """Get blob with metadata loaded."""
        blob = self._bucket.blob(key)
        blob.reload()
        return blob
    
    def _handle_gcs_error(self, error: Exception, key: str) -> None:
        """Convert GCS errors to storage exceptions."""
        if isinstance(error, NotFound):
            raise StorageNotFoundError(f"Object not found in GCS: {key}")
        elif isinstance(error, Forbidden):
            raise StoragePermissionError(
                f"Permission denied accessing GCS object '{key}'. "
                f"Check IAM permissions for the service account."
            )
        elif isinstance(error, Conflict):
            raise StorageError(f"Conflict accessing GCS object '{key}': {error}")
        else:
            raise StorageError(f"GCS operation failed: {error}")
```

### Configuration Integration
```python
# Add to src/core/storage/config.py

@dataclass(frozen=True)
class GCSStorageConfig:
    """Google Cloud Storage configuration (immutable)."""
    bucket: str
    prefix: str = ""
    project_id: Optional[str] = None
    credentials_path: Optional[str] = None
    public_url_expiry: int = 3600
    location: str = "us-central1"
    storage_class: str = "STANDARD"
    
    def __post_init__(self):
        """Validate GCS configuration."""
        if not self.bucket:
            raise StorageConfigurationError(
                "GCS bucket name is required. Set ARTIFACT_GCS_BUCKET environment variable."
            )
        
        # Validate bucket name (GCS rules)
        if len(self.bucket) < 3 or len(self.bucket) > 63:
            raise StorageConfigurationError(
                f"GCS bucket name must be 3-63 characters long, got: {self.bucket}"
            )
        
        if self.bucket.startswith("goog") or "google" in self.bucket:
            raise StorageConfigurationError(
                f"GCS bucket name cannot start with 'goog' or contain 'google': {self.bucket}"
            )
        
        # Validate credentials path if provided
        if self.credentials_path and not Path(self.credentials_path).exists():
            raise StorageConfigurationError(
                f"GCS credentials file not found: {self.credentials_path}"
            )
    
    @classmethod
    def from_env_dict(cls, env_dict: Dict[str, str]) -> "GCSStorageConfig":
        """Create from environment dictionary."""
        bucket = env_dict.get("gcs_bucket", "")
        if not bucket:
            raise StorageConfigurationError(
                "ARTIFACT_GCS_BUCKET is required for GCS storage.\n"
                "Example: ARTIFACT_GCS_BUCKET=my-artifacts-bucket"
            )
        
        return cls(
            bucket=bucket,
            prefix=env_dict.get("gcs_prefix", ""),
            project_id=env_dict.get("gcs_project_id"),
            credentials_path=env_dict.get("gcs_credentials_path"),
            public_url_expiry=int(env_dict.get("gcs_public_url_expiry", "3600")),
            location=env_dict.get("gcs_location", "us-central1"),
            storage_class=env_dict.get("gcs_storage_class", "STANDARD"),
        )
```

## Parent/Sub Tasks
- Parent Task: TASK-20250121-01 (Add Cloud Storage Support for Artifacts)
- Dependencies: TASK-20250121-02 (Storage Backend Abstraction)

## Cross-Task Validation
- Must implement complete StorageBackend protocol
- Must work seamlessly with StorageManager
- Error messages must be consistent with other backends
- URL generation must follow same patterns as S3

## Implementation Details

### Files to Create

1. **src/core/storage/backends/gcs.py**
   - Complete implementation as shown above
   - Support for ADC and service accounts
   - Resumable uploads for large files

2. **tests/test_gcs_storage_backend.py**
   - Mock google-cloud-storage operations
   - Test authentication methods
   - Test error scenarios

### Files to Modify

1. **src/core/storage/manager.py**
   - Add GCS backend creation:
   ```python
   elif backend_type == "gcs":
       from .backends.gcs import GCSStorageBackend
       return GCSStorageBackend(**config)
   ```

2. **pyproject.toml**
   - Add optional dependency:
   ```toml
   [tool.poetry.extras]
   gcs = ["google-cloud-storage>=2.10.0"]
   ```

3. **.env.example**
   - Add GCS examples:
   ```bash
   # Google Cloud Storage Configuration
   # ARTIFACT_STORAGE_BACKENDS=gcs
   # ARTIFACT_GCS_BUCKET=my-gcs-bucket
   # ARTIFACT_GCS_PREFIX=praxis/
   # ARTIFACT_GCS_PROJECT_ID=my-project-id
   # ARTIFACT_GCS_CREDENTIALS_PATH=/path/to/service-account.json
   ```

### Testing Approach

1. **Unit Tests with Mocks**
   ```python
   @pytest.fixture
   def mock_gcs_client():
       with patch('google.cloud.storage.Client') as mock:
           yield mock
   
   async def test_gcs_upload(mock_gcs_client):
       # Setup mocks
       mock_bucket = MagicMock()
       mock_blob = MagicMock()
       mock_gcs_client.return_value.bucket.return_value = mock_bucket
       mock_bucket.blob.return_value = mock_blob
       
       backend = GCSStorageBackend(bucket="test-bucket")
       result = await backend.save("test.txt", "content")
       
       mock_blob.upload_from_string.assert_called_once()
   ```

2. **Integration with Storage Emulator**
   ```python
   @pytest.mark.integration
   async def test_gcs_with_emulator():
       # Requires storage emulator running
       backend = GCSStorageBackend(
           bucket="test-bucket",
           emulator_host="http://localhost:9023"
       )
       # Real operations...
   ```

### Authentication Guide

Document authentication options:

```markdown
## GCS Authentication

The GCS backend supports multiple authentication methods:

1. **Application Default Credentials (Recommended)**
   - Works automatically on GCE, GKE, Cloud Run
   - Or set `GOOGLE_APPLICATION_CREDENTIALS` environment variable

2. **Service Account Key File**
   ```bash
   ARTIFACT_GCS_CREDENTIALS_PATH=/path/to/key.json
   ```

3. **gcloud CLI Authentication** (for development)
   ```bash
   gcloud auth application-default login
   ```

Required IAM permissions:
- `storage.objects.create`
- `storage.objects.get`
- `storage.objects.delete`
- `storage.objects.list`
- `storage.buckets.get`

Grant with:
```bash
gcloud projects add-iam-policy-binding PROJECT_ID \
  --member="serviceAccount:SA_EMAIL" \
  --role="roles/storage.objectAdmin"
```
```

## Notes
- ADC is preferred for GCP environments
- Service account keys should be avoided in production
- Signed URLs require service account credentials
- Consider using uniform bucket-level access
- Storage classes affect cost and performance