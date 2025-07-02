# TASK-20250121-03 - Implement S3 Storage Backend
Status: BACKLOG
Priority: HIGH
Assignee: TBD
Created: 2025-01-21
Updated: 2025-01-21

## User Story
As a DevOps engineer using AWS
I want artifacts automatically uploaded to S3
So that I can leverage existing S3 infrastructure and avoid local storage limits

## Acceptance Criteria
- [ ] S3StorageBackend implements complete StorageBackend protocol
- [ ] IAM role authentication works without any credentials in code
- [ ] Falls back to credential chain (env vars, ~/.aws/credentials, IAM role)
- [ ] Multipart upload for files > 5MB
- [ ] Generates presigned URLs with configurable expiration
- [ ] Handles S3-specific errors gracefully (bucket not found, access denied, etc.)
- [ ] Supports custom endpoint URLs for S3-compatible services (MinIO, etc.)
- [ ] Respects AWS_REGION or ARTIFACT_S3_REGION configuration
- [ ] Implements retry logic for transient S3 errors
- [ ] Proper cleanup of failed multipart uploads
- [ ] Type hints and comprehensive documentation

## Gherkin Scenarios
```gherkin
Feature: S3 Storage Backend

Scenario: Upload small file to S3
  Given S3 backend configured with bucket "test-bucket"
  When I save a 1KB file "test.txt"
  Then the file is uploaded to S3 at "test.txt"
  And the response includes the S3 ETag
  And the response includes the S3 version ID if versioning enabled

Scenario: Upload large file using multipart
  Given S3 backend configured with bucket "test-bucket"
  When I save a 100MB file "large.bin"
  Then the file is uploaded using multipart upload
  And progress is logged during upload
  And the complete file exists in S3

Scenario: Generate presigned URL
  Given a file "report.pdf" exists in S3
  When I request a URL with 1 hour expiration
  Then I receive a presigned URL starting with "https://"
  And the URL contains "X-Amz-Expires=3600"
  And the URL is accessible without authentication

Scenario: Handle bucket not found
  Given S3 backend configured with non-existent bucket
  When I try to save a file
  Then StorageError is raised
  And error message mentions "bucket does not exist"
  And suggestions for fixing are provided

Scenario: IAM role authentication
  Given the code runs on EC2 with IAM role
  And no AWS credentials in environment
  When S3 backend initializes
  Then it successfully uses IAM role credentials
  And no credential errors occur
```

## Testing & Validation Steps

### Unit Tests
- [ ] Mock boto3 client for all tests
- [ ] Test successful upload with mock S3
- [ ] Test multipart upload triggers for large files
- [ ] Test presigned URL generation
- [ ] Test handling of S3 exceptions (NoSuchBucket, AccessDenied, etc.)
- [ ] Test retry logic with transient errors
- [ ] Test credential chain fallback
- [ ] Test custom endpoint URL configuration
- [ ] Test metadata and content-type handling
- [ ] Test list operation with pagination

### Integration Tests (with real S3 or LocalStack)
- [ ] Upload and download round-trip
- [ ] Multipart upload for 100MB+ file
- [ ] Presigned URL actually works
- [ ] IAM role authentication (if running on AWS)
- [ ] Cross-region bucket access
- [ ] S3 Transfer Acceleration (if enabled)
- [ ] Bucket versioning support

### Performance Tests
- [ ] Measure overhead vs direct S3 upload
- [ ] Concurrent uploads don't bottleneck
- [ ] Memory usage stays flat during large uploads
- [ ] Connection pooling works efficiently

## Behavioral Contract

### S3StorageBackend Implementation
```python
# src/core/storage/backends/s3.py

import asyncio
import hashlib
import mimetypes
from datetime import datetime
from typing import Dict, Any, Optional, List, Union
from urllib.parse import urlparse

import aioboto3
import boto3
from botocore.exceptions import ClientError, BotoCoreError

from ..exceptions import (
    StorageError,
    StorageNotFoundError,
    StoragePermissionError,
    StorageConfigurationError,
)

class S3StorageBackend:
    """AWS S3 storage backend implementation."""
    
    # Multipart upload threshold (5MB)
    MULTIPART_THRESHOLD = 5 * 1024 * 1024
    # Multipart chunk size (5MB minimum for S3)
    MULTIPART_CHUNKSIZE = 5 * 1024 * 1024
    
    def __init__(
        self,
        bucket: str,
        prefix: str = "",
        region: Optional[str] = None,
        endpoint_url: Optional[str] = None,
        **kwargs
    ):
        """
        Initialize S3 storage backend.
        
        Args:
            bucket: S3 bucket name
            prefix: Optional prefix for all keys
            region: AWS region (defaults to AWS_REGION env var)
            endpoint_url: Custom endpoint for S3-compatible services
            access_key_id: Optional explicit credentials
            secret_access_key: Optional explicit credentials
            session_token: Optional session token
            use_accelerate_endpoint: Enable S3 Transfer Acceleration
        """
        self.bucket = bucket
        self.prefix = prefix.rstrip('/') + '/' if prefix else ''
        self.region = region
        self.endpoint_url = endpoint_url
        
        # Create session with proper credential chain
        self.session = self._create_session(kwargs)
        
        # Validate bucket exists and we have access
        self._validate_bucket_access()
    
    def _create_session(self, kwargs: Dict[str, Any]) -> boto3.Session:
        """Create boto3 session with proper authentication."""
        # Start with environment defaults
        session_kwargs = {}
        
        # Only add credentials if explicitly provided
        if 'access_key_id' in kwargs and 'secret_access_key' in kwargs:
            session_kwargs.update({
                'aws_access_key_id': kwargs['access_key_id'],
                'aws_secret_access_key': kwargs['secret_access_key'],
                'aws_session_token': kwargs.get('session_token'),
            })
        
        # Region configuration
        if self.region:
            session_kwargs['region_name'] = self.region
            
        return boto3.Session(**session_kwargs)
    
    def _validate_bucket_access(self) -> None:
        """Validate bucket exists and we have access."""
        try:
            s3 = self.session.client('s3', endpoint_url=self.endpoint_url)
            s3.head_bucket(Bucket=self.bucket)
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == '404':
                raise StorageConfigurationError(
                    f"S3 bucket '{self.bucket}' does not exist. "
                    f"Please create it or check the bucket name."
                )
            elif error_code == '403':
                raise StoragePermissionError(
                    f"Access denied to S3 bucket '{self.bucket}'. "
                    f"Check IAM permissions for s3:ListBucket and s3:GetBucketLocation."
                )
            else:
                raise StorageError(f"Failed to access S3 bucket: {e}")
        except BotoCoreError as e:
            raise StorageError(
                f"Failed to connect to S3: {e}. "
                f"Check your network connection and AWS configuration."
            )
    
    @property
    def backend_type(self) -> str:
        return "s3"
    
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
        """Save content to S3."""
        full_key = self._make_key(key)
        
        # Convert string to bytes
        if isinstance(content, str):
            content_bytes = content.encode('utf-8')
        else:
            content_bytes = content
        
        # Detect content type
        if not content_type:
            content_type = mimetypes.guess_type(key)[0] or 'application/octet-stream'
        
        # Prepare S3 metadata
        s3_metadata = {
            'ContentType': content_type,
            'Metadata': metadata or {}
        }
        
        # Use multipart for large files
        if len(content_bytes) > self.MULTIPART_THRESHOLD:
            result = await self._multipart_upload(full_key, content_bytes, s3_metadata)
        else:
            result = await self._simple_upload(full_key, content_bytes, s3_metadata)
        
        return {
            'key': key,  # Return original key without prefix
            'size': len(content_bytes),
            'content_type': content_type,
            'etag': result['ETag'].strip('"'),
            'metadata': {
                'storage_backend': 's3',
                's3_bucket': self.bucket,
                's3_key': full_key,
                's3_version_id': result.get('VersionId'),
                **(metadata or {})
            }
        }
    
    async def _simple_upload(
        self,
        key: str,
        content: bytes,
        s3_metadata: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Simple upload for small files."""
        async with aioboto3.Session().client(
            's3',
            endpoint_url=self.endpoint_url,
            region_name=self.region
        ) as s3:
            try:
                response = await s3.put_object(
                    Bucket=self.bucket,
                    Key=key,
                    Body=content,
                    **s3_metadata
                )
                return response
            except ClientError as e:
                self._handle_s3_error(e, key)
    
    async def _multipart_upload(
        self,
        key: str,
        content: bytes,
        s3_metadata: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Multipart upload for large files."""
        async with aioboto3.Session().client(
            's3',
            endpoint_url=self.endpoint_url,
            region_name=self.region
        ) as s3:
            try:
                # Initiate multipart upload
                response = await s3.create_multipart_upload(
                    Bucket=self.bucket,
                    Key=key,
                    **s3_metadata
                )
                upload_id = response['UploadId']
                
                # Upload parts
                parts = []
                for i, chunk in enumerate(self._chunk_bytes(content, self.MULTIPART_CHUNKSIZE)):
                    part_number = i + 1
                    response = await s3.upload_part(
                        Bucket=self.bucket,
                        Key=key,
                        PartNumber=part_number,
                        UploadId=upload_id,
                        Body=chunk
                    )
                    parts.append({
                        'ETag': response['ETag'],
                        'PartNumber': part_number
                    })
                
                # Complete multipart upload
                response = await s3.complete_multipart_upload(
                    Bucket=self.bucket,
                    Key=key,
                    UploadId=upload_id,
                    MultipartUpload={'Parts': parts}
                )
                return response
                
            except Exception as e:
                # Abort multipart upload on error
                try:
                    await s3.abort_multipart_upload(
                        Bucket=self.bucket,
                        Key=key,
                        UploadId=upload_id
                    )
                except:
                    pass  # Best effort cleanup
                
                if isinstance(e, ClientError):
                    self._handle_s3_error(e, key)
                else:
                    raise StorageError(f"Failed to upload to S3: {e}")
    
    def _chunk_bytes(self, data: bytes, chunk_size: int):
        """Yield chunks of bytes."""
        for i in range(0, len(data), chunk_size):
            yield data[i:i + chunk_size]
    
    async def read(self, key: str) -> bytes:
        """Read content from S3."""
        full_key = self._make_key(key)
        
        async with aioboto3.Session().client(
            's3',
            endpoint_url=self.endpoint_url,
            region_name=self.region
        ) as s3:
            try:
                response = await s3.get_object(Bucket=self.bucket, Key=full_key)
                return await response['Body'].read()
            except ClientError as e:
                if e.response['Error']['Code'] == 'NoSuchKey':
                    raise StorageNotFoundError(f"Key not found in S3: {key}")
                self._handle_s3_error(e, key)
    
    async def exists(self, key: str) -> bool:
        """Check if key exists in S3."""
        full_key = self._make_key(key)
        
        async with aioboto3.Session().client(
            's3',
            endpoint_url=self.endpoint_url,
            region_name=self.region
        ) as s3:
            try:
                await s3.head_object(Bucket=self.bucket, Key=full_key)
                return True
            except ClientError as e:
                if e.response['Error']['Code'] == '404':
                    return False
                self._handle_s3_error(e, key)
    
    async def delete(self, key: str) -> bool:
        """Delete key from S3."""
        full_key = self._make_key(key)
        
        async with aioboto3.Session().client(
            's3',
            endpoint_url=self.endpoint_url,
            region_name=self.region
        ) as s3:
            try:
                await s3.delete_object(Bucket=self.bucket, Key=full_key)
                return True
            except ClientError as e:
                if e.response['Error']['Code'] == 'NoSuchKey':
                    return False
                self._handle_s3_error(e, key)
    
    async def list(self, prefix: str = "") -> List[str]:
        """List keys with given prefix."""
        full_prefix = self._make_key(prefix)
        keys = []
        
        async with aioboto3.Session().client(
            's3',
            endpoint_url=self.endpoint_url,
            region_name=self.region
        ) as s3:
            paginator = s3.get_paginator('list_objects_v2')
            async for page in paginator.paginate(
                Bucket=self.bucket,
                Prefix=full_prefix
            ):
                for obj in page.get('Contents', []):
                    # Remove our base prefix from returned keys
                    key = obj['Key']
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
        """Generate presigned URL for S3 object."""
        full_key = self._make_key(key)
        
        if public:
            # Return public URL (assumes bucket allows public access)
            if self.endpoint_url:
                base_url = self.endpoint_url.rstrip('/')
                return f"{base_url}/{self.bucket}/{full_key}"
            else:
                # Standard S3 URL
                return f"https://{self.bucket}.s3.amazonaws.com/{full_key}"
        
        # Generate presigned URL
        expires_in = expires_in or 3600  # Default 1 hour
        
        # Must use sync client for presigned URLs
        s3 = self.session.client('s3', endpoint_url=self.endpoint_url)
        try:
            url = s3.generate_presigned_url(
                'get_object',
                Params={'Bucket': self.bucket, 'Key': full_key},
                ExpiresIn=expires_in
            )
            return url
        except ClientError as e:
            self._handle_s3_error(e, key)
    
    async def get_metadata(self, key: str) -> Dict[str, Any]:
        """Get object metadata from S3."""
        full_key = self._make_key(key)
        
        async with aioboto3.Session().client(
            's3',
            endpoint_url=self.endpoint_url,
            region_name=self.region
        ) as s3:
            try:
                response = await s3.head_object(Bucket=self.bucket, Key=full_key)
                return {
                    'size': response['ContentLength'],
                    'last_modified': response['LastModified'].isoformat(),
                    'content_type': response.get('ContentType', 'application/octet-stream'),
                    'etag': response['ETag'].strip('"'),
                    'version_id': response.get('VersionId'),
                    's3_metadata': response.get('Metadata', {}),
                }
            except ClientError as e:
                if e.response['Error']['Code'] == '404':
                    raise StorageNotFoundError(f"Key not found in S3: {key}")
                self._handle_s3_error(e, key)
    
    def _handle_s3_error(self, error: ClientError, key: str) -> None:
        """Convert S3 errors to storage exceptions."""
        error_code = error.response['Error']['Code']
        error_message = error.response['Error']['Message']
        
        if error_code in ('NoSuchBucket',):
            raise StorageConfigurationError(
                f"S3 bucket '{self.bucket}' not found: {error_message}"
            )
        elif error_code in ('AccessDenied', 'Forbidden'):
            raise StoragePermissionError(
                f"Permission denied accessing S3 key '{key}': {error_message}"
            )
        elif error_code in ('RequestTimeout', 'SlowDown'):
            raise StorageError(
                f"S3 request failed (retryable): {error_message}"
            )
        else:
            raise StorageError(f"S3 operation failed: {error_message}")
```

### Configuration Integration
```python
# Add to src/core/storage/config.py

@dataclass
class S3StorageConfig:
    """Configuration for S3 storage backend."""
    bucket: str
    prefix: str = ""
    region: Optional[str] = None
    endpoint_url: Optional[str] = None
    public_url_expiry: int = 3600
    use_accelerate_endpoint: bool = False
    
    @classmethod
    def from_env(cls) -> "S3StorageConfig":
        """Create S3 config from environment variables."""
        bucket = os.getenv("ARTIFACT_S3_BUCKET")
        if not bucket:
            raise StorageConfigurationError(
                "ARTIFACT_S3_BUCKET is required for S3 storage"
            )
        
        return cls(
            bucket=bucket,
            prefix=os.getenv("ARTIFACT_S3_PREFIX", ""),
            region=os.getenv("ARTIFACT_S3_REGION", os.getenv("AWS_REGION")),
            endpoint_url=os.getenv("ARTIFACT_S3_ENDPOINT_URL"),
            public_url_expiry=int(os.getenv("ARTIFACT_S3_PUBLIC_URL_EXPIRY", "3600")),
            use_accelerate_endpoint=os.getenv("ARTIFACT_S3_ACCELERATE", "false").lower() == "true",
        )
```

## Parent/Sub Tasks
- Parent Task: TASK-20250121-01 (Add Cloud Storage Support for Artifacts)
- Dependencies: TASK-20250121-02 (Storage Backend Abstraction)

## Cross-Task Validation
- Must implement complete StorageBackend protocol
- Must work seamlessly with StorageManager
- Configuration must integrate with existing system
- Error handling must use common exception hierarchy

## Implementation Details

### Files to Create

1. **src/core/storage/backends/s3.py**
   - Complete S3StorageBackend implementation as shown above
   - Comprehensive error handling
   - Multipart upload support
   - Presigned URL generation

2. **tests/test_s3_storage_backend.py**
   - Mock all boto3 operations
   - Test success paths and error scenarios
   - Verify retry logic works correctly
   - Test configuration options

### Files to Modify

1. **src/core/storage/config.py**
   - Add S3StorageConfig class
   - Update StorageConfig.get_backend_config() to return S3 config
   - Add S3 config validation

2. **src/core/storage/manager.py**
   - Update _create_backend() to handle "s3" type
   - Import S3StorageBackend

3. **pyproject.toml**
   - Add boto3 and aioboto3 to optional dependencies:
   ```toml
   [tool.poetry.extras]
   s3 = ["boto3>=1.26.0", "aioboto3>=11.0.0"]
   ```

4. **.env.example**
   - Add S3 configuration examples:
   ```bash
   # S3 Storage Configuration
   ARTIFACT_S3_BUCKET=my-artifacts-bucket
   ARTIFACT_S3_PREFIX=praxis/
   ARTIFACT_S3_REGION=us-east-1
   # ARTIFACT_S3_ENDPOINT_URL=http://localhost:9000  # For MinIO/LocalStack
   ARTIFACT_S3_PUBLIC_URL_EXPIRY=3600
   ```

### Testing Approach

1. **Unit Tests with Mocks**
   ```python
   @pytest.fixture
   def mock_s3_client():
       with patch('aioboto3.Session') as mock:
           yield mock
   
   async def test_s3_upload_success(mock_s3_client):
       # Configure mock
       mock_client = MagicMock()
       mock_s3_client.return_value.client.return_value.__aenter__.return_value = mock_client
       mock_client.put_object.return_value = {'ETag': '"abc123"'}
       
       # Test upload
       backend = S3StorageBackend(bucket="test-bucket")
       result = await backend.save("test.txt", "content")
       
       # Verify
       assert result['etag'] == 'abc123'
       mock_client.put_object.assert_called_once()
   ```

2. **Integration Tests with LocalStack**
   ```python
   @pytest.mark.integration
   async def test_s3_real_upload():
       # Requires LocalStack running
       backend = S3StorageBackend(
           bucket="test-bucket",
           endpoint_url="http://localhost:4566"
       )
       # Real S3 operations...
   ```

### Error Messages

Provide helpful, actionable error messages:

```
StorageConfigurationError: S3 bucket 'my-bucket' does not exist.
Please create it using: aws s3 mb s3://my-bucket
Or check if you have the correct bucket name.

StoragePermissionError: Access denied to S3 bucket 'my-bucket'.
Required permissions:
- s3:ListBucket
- s3:GetObject
- s3:PutObject
- s3:DeleteObject

Check your IAM policy or bucket policy.
```

### Performance Considerations

1. **Connection Pooling**
   - aioboto3 handles connection pooling automatically
   - Configure max pool connections if needed

2. **Multipart Uploads**
   - Use for files > 5MB
   - Parallelize part uploads for better performance
   - Clean up failed uploads

3. **Retries**
   - Use boto3's built-in retry mechanism
   - Configure exponential backoff
   - Set reasonable timeout limits

## Notes
- IAM role authentication is the preferred method
- Multipart upload is critical for large files
- Presigned URLs enable secure sharing without credentials
- Error messages must be helpful and actionable
- Consider S3 costs in high-volume scenarios