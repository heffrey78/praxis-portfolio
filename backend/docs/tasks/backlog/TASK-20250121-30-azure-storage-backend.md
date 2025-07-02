# TASK-20250121-09 - Implement Azure Storage Backend
Status: BACKLOG
Priority: MEDIUM
Assignee: TBD
Created: 2025-01-21
Updated: 2025-01-21

## User Story
As a DevOps engineer using Microsoft Azure
I want artifacts automatically uploaded to Azure Blob Storage
So that I can leverage existing Azure infrastructure

## Acceptance Criteria
- [ ] AzureStorageBackend implements complete StorageBackend protocol
- [ ] Managed Identity authentication works on Azure resources
- [ ] Connection string authentication supported
- [ ] Storage account key authentication supported
- [ ] SAS token authentication supported
- [ ] Generates SAS URLs with configurable expiration
- [ ] Handles Azure-specific errors gracefully
- [ ] Supports blob tiers (Hot, Cool, Archive)
- [ ] Compatible with Azurite emulator for testing
- [ ] Type hints and comprehensive documentation

## Gherkin Scenarios
```gherkin
Feature: Azure Storage Backend

Scenario: Upload file to Azure Blob Storage
  Given Azure backend configured with container "test-container"
  When I save a file "test.txt"
  Then the file is uploaded to Azure
  And the blob has correct metadata
  And the blob tier is set appropriately

Scenario: Generate SAS URL
  Given a blob exists in Azure Storage
  When I request a URL with 4 hour expiration
  Then I receive a SAS URL
  And the URL includes proper permissions
  And the URL works without authentication

Scenario: Managed Identity authentication
  Given running on Azure VM with managed identity
  And no credentials explicitly configured
  When Azure backend initializes
  Then it successfully uses managed identity
  And no authentication errors occur

Scenario: Handle container not found
  Given Azure backend with non-existent container
  When I try to save a file
  Then StorageConfigurationError is raised
  And error suggests creating the container
  And azure CLI command is provided
```

## Testing & Validation Steps

### Unit Tests
- [ ] Mock azure-storage-blob client
- [ ] Test successful upload flow
- [ ] Test SAS URL generation
- [ ] Test different authentication methods
- [ ] Test error handling scenarios
- [ ] Test blob tier settings
- [ ] Test with Azurite emulator

### Integration Tests
- [ ] Upload/download with real Azure Storage
- [ ] SAS URLs work correctly
- [ ] Different authentication methods work
- [ ] Blob tiers set correctly
- [ ] Cross-region replication works

### Performance Tests
- [ ] Large file uploads use blocks
- [ ] Connection pooling works efficiently
- [ ] Concurrent operations supported

## Behavioral Contract

### AzureStorageBackend Implementation
```python
# src/core/storage/backends/azure.py

import asyncio
import hashlib
import mimetypes
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Union
from urllib.parse import urlparse

from azure.storage.blob import (
    BlobServiceClient,
    BlobClient,
    ContainerClient,
    BlobSasPermissions,
    generate_blob_sas,
    BlobBlock,
    StandardBlobTier,
)
from azure.core.exceptions import (
    ResourceNotFoundError,
    ResourceExistsError,
    HttpResponseError,
)
from azure.identity import DefaultAzureCredential, ManagedIdentityCredential

from ..exceptions import (
    StorageError,
    StorageNotFoundError,
    StoragePermissionError,
    StorageConfigurationError,
)

class AzureStorageBackend:
    """Azure Blob Storage backend implementation."""
    
    # Block size for large uploads (4MB)
    BLOCK_SIZE = 4 * 1024 * 1024
    # Threshold for using block upload (5MB)
    BLOCK_UPLOAD_THRESHOLD = 5 * 1024 * 1024
    
    def __init__(
        self,
        container: str,
        storage_account: Optional[str] = None,
        prefix: str = "",
        connection_string: Optional[str] = None,
        storage_key: Optional[str] = None,
        sas_token: Optional[str] = None,
        use_managed_identity: bool = True,
        endpoint_suffix: str = "core.windows.net",
        **kwargs
    ):
        """
        Initialize Azure storage backend.
        
        Args:
            container: Azure container name
            storage_account: Storage account name
            prefix: Optional prefix for all blobs
            connection_string: Full connection string
            storage_key: Storage account key
            sas_token: Shared Access Signature token
            use_managed_identity: Use managed identity if available
            endpoint_suffix: Azure endpoint suffix (for gov clouds)
            default_tier: Default blob tier (Hot, Cool, Archive)
        """
        self.container_name = container
        self.storage_account = storage_account
        self.prefix = prefix.rstrip('/') + '/' if prefix else ''
        self.connection_string = connection_string
        self.storage_key = storage_key
        self.sas_token = sas_token
        self.use_managed_identity = use_managed_identity
        self.endpoint_suffix = endpoint_suffix
        self.default_tier = kwargs.get('default_tier', 'Hot')
        
        # Initialize client
        self._blob_service_client = self._create_client()
        
        # Get container client
        self._container_client = self._get_container_client()
    
    def _create_client(self) -> BlobServiceClient:
        """Create blob service client with appropriate authentication."""
        try:
            if self.connection_string:
                # Use connection string (includes everything needed)
                return BlobServiceClient.from_connection_string(
                    self.connection_string
                )
            
            elif self.storage_account:
                account_url = f"https://{self.storage_account}.blob.{self.endpoint_suffix}"
                
                if self.storage_key:
                    # Use storage account key
                    return BlobServiceClient(
                        account_url=account_url,
                        credential=self.storage_key
                    )
                elif self.sas_token:
                    # Use SAS token
                    return BlobServiceClient(
                        account_url=account_url,
                        credential=self.sas_token
                    )
                elif self.use_managed_identity:
                    # Try managed identity
                    try:
                        credential = DefaultAzureCredential()
                        return BlobServiceClient(
                            account_url=account_url,
                            credential=credential
                        )
                    except Exception as e:
                        raise StorageConfigurationError(
                            f"Failed to use managed identity: {e}\n"
                            f"Provide connection string or storage key instead."
                        )
                else:
                    raise StorageConfigurationError(
                        "No authentication method provided. "
                        "Set connection_string, storage_key, sas_token, or use managed identity."
                    )
            else:
                raise StorageConfigurationError(
                    "Either connection_string or storage_account is required."
                )
                
        except Exception as e:
            if isinstance(e, StorageConfigurationError):
                raise
            raise StorageConfigurationError(
                f"Failed to create Azure Blob Service client: {e}"
            )
    
    def _get_container_client(self) -> ContainerClient:
        """Get container client, validating it exists."""
        try:
            container_client = self._blob_service_client.get_container_client(
                self.container_name
            )
            # Verify container exists
            container_client.get_container_properties()
            return container_client
            
        except ResourceNotFoundError:
            raise StorageConfigurationError(
                f"Azure container '{self.container_name}' not found. "
                f"Create it with: az storage container create --name {self.container_name} "
                f"--account-name {self.storage_account or 'YOUR_ACCOUNT'}"
            )
        except HttpResponseError as e:
            if e.status_code == 403:
                raise StoragePermissionError(
                    f"Access denied to Azure container '{self.container_name}'. "
                    f"Check your authentication and RBAC permissions."
                )
            raise StorageError(f"Failed to access Azure container: {e}")
    
    @property
    def backend_type(self) -> str:
        return "azure"
    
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
        """Save content to Azure Blob Storage."""
        full_key = self._make_key(key)
        
        # Convert string to bytes
        if isinstance(content, str):
            content_bytes = content.encode('utf-8')
        else:
            content_bytes = content
        
        # Detect content type
        if not content_type:
            content_type = mimetypes.guess_type(key)[0] or 'application/octet-stream'
        
        # Run in executor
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
            'key': key,
            'size': len(content_bytes),
            'content_type': content_type,
            'etag': result['etag'],
            'metadata': {
                'storage_backend': 'azure',
                'azure_container': self.container_name,
                'azure_blob': full_key,
                'azure_version_id': result.get('version_id'),
                **(metadata or {})
            }
        }
    
    def _save_sync(
        self,
        blob_name: str,
        content: bytes,
        metadata: Optional[Dict[str, str]],
        content_type: str
    ) -> Dict[str, Any]:
        """Synchronous save implementation."""
        blob_client = self._container_client.get_blob_client(blob_name)
        
        try:
            # Prepare upload kwargs
            upload_kwargs = {
                'overwrite': True,
                'content_settings': {
                    'content_type': content_type,
                },
                'metadata': metadata or {},
                'standard_blob_tier': StandardBlobTier(self.default_tier),
            }
            
            # Use block upload for large files
            if len(content) > self.BLOCK_UPLOAD_THRESHOLD:
                # Upload in blocks
                blob_client.stage_block(
                    block_id="0",
                    data=content,
                    length=len(content)
                )
                blob_client.commit_block_list(["0"], **upload_kwargs)
            else:
                # Simple upload
                blob_client.upload_blob(content, **upload_kwargs)
            
            # Get properties after upload
            properties = blob_client.get_blob_properties()
            
            return {
                'etag': properties.etag.strip('"') if properties.etag else None,
                'version_id': properties.get('version_id'),
                'last_modified': properties.last_modified.isoformat() if properties.last_modified else None,
            }
            
        except HttpResponseError as e:
            self._handle_azure_error(e, blob_name)
        except Exception as e:
            raise StorageError(f"Failed to upload to Azure: {e}")
    
    async def read(self, key: str) -> bytes:
        """Read content from Azure Blob Storage."""
        full_key = self._make_key(key)
        
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self._read_sync,
            full_key
        )
    
    def _read_sync(self, blob_name: str) -> bytes:
        """Synchronous read implementation."""
        blob_client = self._container_client.get_blob_client(blob_name)
        
        try:
            download_stream = blob_client.download_blob()
            return download_stream.readall()
        except ResourceNotFoundError:
            raise StorageNotFoundError(f"Blob not found in Azure: {blob_name}")
        except HttpResponseError as e:
            self._handle_azure_error(e, blob_name)
    
    async def exists(self, key: str) -> bool:
        """Check if blob exists in Azure."""
        full_key = self._make_key(key)
        
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self._exists_sync,
            full_key
        )
    
    def _exists_sync(self, blob_name: str) -> bool:
        """Synchronous exists check."""
        blob_client = self._container_client.get_blob_client(blob_name)
        return blob_client.exists()
    
    async def delete(self, key: str) -> bool:
        """Delete blob from Azure Storage."""
        full_key = self._make_key(key)
        
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self._delete_sync,
            full_key
        )
    
    def _delete_sync(self, blob_name: str) -> bool:
        """Synchronous delete implementation."""
        blob_client = self._container_client.get_blob_client(blob_name)
        
        try:
            blob_client.delete_blob()
            return True
        except ResourceNotFoundError:
            return False
        except HttpResponseError as e:
            self._handle_azure_error(e, blob_name)
    
    async def list(self, prefix: str = "") -> List[str]:
        """List blobs with given prefix."""
        full_prefix = self._make_key(prefix)
        
        loop = asyncio.get_event_loop()
        blobs = await loop.run_in_executor(
            None,
            self._list_sync,
            full_prefix
        )
        
        # Remove base prefix from results
        keys = []
        for blob_name in blobs:
            if self.prefix and blob_name.startswith(self.prefix):
                blob_name = blob_name[len(self.prefix):]
            keys.append(blob_name)
        
        return keys
    
    def _list_sync(self, prefix: str) -> List[str]:
        """Synchronous list implementation."""
        blobs = self._container_client.list_blobs(name_starts_with=prefix)
        return [blob.name for blob in blobs]
    
    async def get_url(
        self,
        key: str,
        expires_in: Optional[int] = None,
        public: bool = False
    ) -> str:
        """Generate SAS URL for Azure blob."""
        full_key = self._make_key(key)
        
        if public:
            # Return public URL (assumes container allows public access)
            if self.storage_account:
                return f"https://{self.storage_account}.blob.{self.endpoint_suffix}/{self.container_name}/{full_key}"
            else:
                # Parse from connection string
                parsed = self._parse_connection_string()
                account = parsed.get('AccountName', 'unknown')
                return f"https://{account}.blob.{self.endpoint_suffix}/{self.container_name}/{full_key}"
        
        # Generate SAS URL
        expires_in = expires_in or 3600  # Default 1 hour
        
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self._generate_sas_url_sync,
            full_key,
            expires_in
        )
    
    def _generate_sas_url_sync(self, blob_name: str, expires_in: int) -> str:
        """Generate SAS URL synchronously."""
        blob_client = self._container_client.get_blob_client(blob_name)
        
        # Need account key or user delegation key for SAS
        if not self.storage_key and not self.connection_string:
            raise StorageError(
                "SAS URL generation requires storage account key. "
                "Provide storage_key or use connection_string with key."
            )
        
        # Generate SAS token
        sas_token = generate_blob_sas(
            account_name=self.storage_account or self._get_account_name(),
            container_name=self.container_name,
            blob_name=blob_name,
            account_key=self.storage_key or self._get_account_key(),
            permission=BlobSasPermissions(read=True),
            expiry=datetime.utcnow() + timedelta(seconds=expires_in),
        )
        
        # Construct URL
        return f"{blob_client.url}?{sas_token}"
    
    async def get_metadata(self, key: str) -> Dict[str, Any]:
        """Get blob metadata from Azure."""
        full_key = self._make_key(key)
        
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self._get_metadata_sync,
            full_key
        )
    
    def _get_metadata_sync(self, blob_name: str) -> Dict[str, Any]:
        """Get metadata synchronously."""
        blob_client = self._container_client.get_blob_client(blob_name)
        
        try:
            properties = blob_client.get_blob_properties()
            
            return {
                'size': properties.size,
                'last_modified': properties.last_modified.isoformat() if properties.last_modified else None,
                'content_type': properties.content_settings.content_type if properties.content_settings else None,
                'etag': properties.etag.strip('"') if properties.etag else None,
                'blob_tier': properties.blob_tier,
                'version_id': properties.get('version_id'),
                'azure_metadata': properties.metadata or {},
            }
        except ResourceNotFoundError:
            raise StorageNotFoundError(f"Blob not found in Azure: {blob_name}")
        except HttpResponseError as e:
            self._handle_azure_error(e, blob_name)
    
    def _parse_connection_string(self) -> Dict[str, str]:
        """Parse connection string to extract components."""
        if not self.connection_string:
            return {}
        
        parts = {}
        for part in self.connection_string.split(';'):
            if '=' in part:
                key, value = part.split('=', 1)
                parts[key] = value
        return parts
    
    def _get_account_name(self) -> str:
        """Extract account name from connection string."""
        if self.storage_account:
            return self.storage_account
        
        parsed = self._parse_connection_string()
        return parsed.get('AccountName', '')
    
    def _get_account_key(self) -> str:
        """Extract account key from connection string."""
        if self.storage_key:
            return self.storage_key
        
        parsed = self._parse_connection_string()
        return parsed.get('AccountKey', '')
    
    def _handle_azure_error(self, error: HttpResponseError, blob_name: str) -> None:
        """Convert Azure errors to storage exceptions."""
        if error.status_code == 404:
            raise StorageNotFoundError(f"Blob not found in Azure: {blob_name}")
        elif error.status_code == 403:
            raise StoragePermissionError(
                f"Permission denied accessing Azure blob '{blob_name}'. "
                f"Check authentication and RBAC permissions."
            )
        elif error.status_code == 409:
            raise StorageError(f"Conflict accessing Azure blob '{blob_name}': {error}")
        else:
            raise StorageError(f"Azure operation failed: {error}")
```

### Configuration Integration
```python
# Add to src/core/storage/config.py

@dataclass(frozen=True)
class AzureStorageConfig:
    """Azure Blob Storage configuration (immutable)."""
    container: str
    storage_account: Optional[str] = None
    prefix: str = ""
    connection_string: Optional[str] = None
    storage_key: Optional[str] = field(default=None, repr=False)
    sas_token: Optional[str] = field(default=None, repr=False)
    use_managed_identity: bool = True
    public_url_expiry: int = 3600
    default_tier: str = "Hot"
    
    def __post_init__(self):
        """Validate Azure configuration."""
        if not self.container:
            raise StorageConfigurationError(
                "Azure container name is required. "
                "Set ARTIFACT_AZURE_CONTAINER environment variable."
            )
        
        # Need either connection string or storage account
        if not self.connection_string and not self.storage_account:
            raise StorageConfigurationError(
                "Either ARTIFACT_AZURE_CONNECTION_STRING or "
                "ARTIFACT_AZURE_STORAGE_ACCOUNT is required."
            )
        
        # Validate container name (Azure rules)
        if len(self.container) < 3 or len(self.container) > 63:
            raise StorageConfigurationError(
                f"Azure container name must be 3-63 characters long, got: {self.container}"
            )
        
        # Validate tier
        valid_tiers = {"Hot", "Cool", "Archive"}
        if self.default_tier not in valid_tiers:
            raise StorageConfigurationError(
                f"Invalid blob tier '{self.default_tier}'. "
                f"Valid options: {valid_tiers}"
            )
    
    @classmethod
    def from_env_dict(cls, env_dict: Dict[str, str]) -> "AzureStorageConfig":
        """Create from environment dictionary."""
        container = env_dict.get("azure_container", "")
        if not container:
            raise StorageConfigurationError(
                "ARTIFACT_AZURE_CONTAINER is required for Azure storage.\n"
                "Example: ARTIFACT_AZURE_CONTAINER=my-container"
            )
        
        return cls(
            container=container,
            storage_account=env_dict.get("azure_storage_account"),
            prefix=env_dict.get("azure_prefix", ""),
            connection_string=env_dict.get("azure_connection_string"),
            storage_key=env_dict.get("azure_storage_key"),
            sas_token=env_dict.get("azure_sas_token"),
            use_managed_identity=env_dict.get("azure_use_managed_identity", "true").lower() == "true",
            public_url_expiry=int(env_dict.get("azure_public_url_expiry", "3600")),
            default_tier=env_dict.get("azure_default_tier", "Hot"),
        )
```

## Parent/Sub Tasks
- Parent Task: TASK-20250121-01 (Add Cloud Storage Support for Artifacts)
- Dependencies: TASK-20250121-02 (Storage Backend Abstraction)

## Cross-Task Validation
- Must implement complete StorageBackend protocol
- Authentication patterns consistent with other backends
- Error handling follows established patterns
- URL generation compatible with other backends

## Implementation Details

### Files to Create

1. **src/core/storage/backends/azure.py**
   - Complete implementation as shown above
   - Multiple authentication methods
   - Block upload for large files

2. **tests/test_azure_storage_backend.py**
   - Mock azure-storage-blob operations
   - Test all authentication methods
   - Test error scenarios

### Files to Modify

1. **src/core/storage/manager.py**
   - Add Azure backend creation:
   ```python
   elif backend_type == "azure":
       from .backends.azure import AzureStorageBackend
       return AzureStorageBackend(**config)
   ```

2. **pyproject.toml**
   - Add optional dependency:
   ```toml
   [tool.poetry.extras]
   azure = ["azure-storage-blob>=12.19.0", "azure-identity>=1.14.0"]
   ```

3. **.env.example**
   - Add Azure examples:
   ```bash
   # Azure Blob Storage Configuration
   # ARTIFACT_STORAGE_BACKENDS=azure
   # ARTIFACT_AZURE_CONTAINER=my-container
   # ARTIFACT_AZURE_STORAGE_ACCOUNT=myaccount
   # ARTIFACT_AZURE_PREFIX=praxis/
   
   # Authentication (choose one):
   # Option 1: Connection String (includes everything)
   # ARTIFACT_AZURE_CONNECTION_STRING=DefaultEndpointsProtocol=https;AccountName=...
   
   # Option 2: Storage Account Key
   # ARTIFACT_AZURE_STORAGE_KEY=your-storage-key
   
   # Option 3: SAS Token
   # ARTIFACT_AZURE_SAS_TOKEN=?sv=2021-06-08&ss=b&srt=co&...
   
   # Option 4: Managed Identity (default on Azure)
   # ARTIFACT_AZURE_USE_MANAGED_IDENTITY=true
   ```

### Authentication Documentation

```markdown
## Azure Authentication

The Azure backend supports multiple authentication methods:

1. **Managed Identity (Recommended for Azure resources)**
   - Works automatically on Azure VMs, App Service, AKS
   - No credentials needed in code

2. **Connection String**
   ```bash
   ARTIFACT_AZURE_CONNECTION_STRING="DefaultEndpointsProtocol=https;AccountName=myaccount;AccountKey=..."
   ```

3. **Storage Account Key**
   ```bash
   ARTIFACT_AZURE_STORAGE_ACCOUNT=myaccount
   ARTIFACT_AZURE_STORAGE_KEY=your-key
   ```

4. **SAS Token**
   ```bash
   ARTIFACT_AZURE_STORAGE_ACCOUNT=myaccount
   ARTIFACT_AZURE_SAS_TOKEN=?sv=2021-06-08&ss=b&...
   ```

Required RBAC roles:
- `Storage Blob Data Contributor` (for read/write)
- `Storage Blob Data Reader` (for read-only)

Assign role:
```bash
az role assignment create \
  --assignee <identity> \
  --role "Storage Blob Data Contributor" \
  --scope /subscriptions/<sub>/resourceGroups/<rg>/providers/Microsoft.Storage/storageAccounts/<account>
```
```

### Testing with Azurite

```python
@pytest.mark.integration
async def test_azure_with_azurite():
    """Test with Azurite emulator."""
    # Azurite connection string
    conn_str = (
        "DefaultEndpointsProtocol=http;"
        "AccountName=devstoreaccount1;"
        "AccountKey=Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMGw==;"
        "BlobEndpoint=http://127.0.0.1:10000/devstoreaccount1;"
    )
    
    backend = AzureStorageBackend(
        container="test",
        connection_string=conn_str
    )
    
    # Test operations...
```

## Notes
- Managed Identity is preferred for Azure environments
- Connection strings include all auth info but should be protected
- SAS tokens provide fine-grained access control
- Consider blob lifecycle management for cost optimization
- Archive tier requires rehydration before access