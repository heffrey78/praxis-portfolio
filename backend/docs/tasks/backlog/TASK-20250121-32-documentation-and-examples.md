# TASK-20250121-11 - Update Documentation and Examples
Status: BACKLOG
Priority: MEDIUM
Assignee: TBD
Created: 2025-01-21
Updated: 2025-01-21

## User Story
As a developer using Praxis
I want clear documentation and examples for cloud storage
So that I can quickly configure and use the feature effectively

## Acceptance Criteria
- [ ] README updated with cloud storage overview
- [ ] Configuration guide with examples for each provider
- [ ] Migration guide from local-only to cloud storage
- [ ] Troubleshooting guide for common issues
- [ ] API reference for new methods
- [ ] Example pipelines using cloud storage
- [ ] Performance tuning guide
- [ ] Security best practices documented
- [ ] Cost optimization tips included
- [ ] Video tutorial for setup (optional)

## Gherkin Scenarios
```gherkin
Feature: Documentation Completeness

Scenario: Developer finds setup instructions
  Given a developer wants to enable S3 storage
  When they read the documentation
  Then they find step-by-step setup instructions
  And example .env configuration
  And IAM permission requirements
  And can set up S3 in under 5 minutes

Scenario: Troubleshooting common errors
  Given a developer encounters "bucket not found" error
  When they check the troubleshooting guide
  Then they find the exact error message
  And clear steps to resolve it
  And preventive measures for the future

Scenario: Example code demonstrates features
  Given a developer wants to use cloud URLs
  When they look at examples
  Then they find working code snippets
  And can copy-paste into their pipeline
  And the examples follow best practices
```

## Testing & Validation Steps

### Documentation Review
- [ ] Technical accuracy verified
- [ ] Examples tested and working
- [ ] Links all valid
- [ ] Code snippets syntax highlighted
- [ ] Consistent formatting throughout

### User Testing
- [ ] New user can set up cloud storage
- [ ] Existing user can migrate smoothly
- [ ] Error messages lead to solutions
- [ ] Performance tips improve speed

## Behavioral Contract

### Documentation Structure

#### 1. Main README Update
```markdown
# docs/storage/README.md

# Cloud Storage for Artifacts

Praxis now supports automatic upload of pipeline artifacts to cloud storage providers (AWS S3, Google Cloud Storage, Azure Blob Storage) while maintaining local copies for fast access.

## Quick Start

### Enable S3 Storage (5 minutes)

1. Set environment variables:
   ```bash
   export ARTIFACT_STORAGE_MODE=hybrid
   export ARTIFACT_STORAGE_BACKENDS=local,s3
   export ARTIFACT_S3_BUCKET=my-artifacts-bucket
   ```

2. Ensure AWS credentials are configured:
   ```bash
   # Option 1: AWS CLI
   aws configure

   # Option 2: IAM Role (EC2/ECS/Lambda)
   # Automatically detected

   # Option 3: Environment variables
   export AWS_ACCESS_KEY_ID=...
   export AWS_SECRET_ACCESS_KEY=...
   ```

3. Run your pipeline - artifacts automatically upload to S3!

## Features

- **Zero Code Changes**: Existing plugins work without modification
- **Hybrid Storage**: Keep local copies while uploading to cloud
- **Multi-Cloud**: Support for S3, GCS, and Azure
- **Resilient**: Automatic retries and fallback to local storage
- **Secure**: IAM roles, encryption, and signed URLs
- **Fast**: Async uploads don't slow pipelines

## Storage Modes

### Local Only (Default)
```bash
# No configuration needed - works out of the box
ARTIFACT_STORAGE_MODE=local
```

### Cloud Only
```bash
# All artifacts go directly to cloud
ARTIFACT_STORAGE_MODE=cloud
ARTIFACT_STORAGE_BACKENDS=s3
ARTIFACT_S3_BUCKET=my-bucket
```

### Hybrid (Recommended)
```bash
# Save locally AND upload to cloud
ARTIFACT_STORAGE_MODE=hybrid
ARTIFACT_STORAGE_BACKENDS=local,s3
ARTIFACT_S3_BUCKET=my-bucket
```

## Supported Providers

- [AWS S3](./providers/s3.md) - Including S3-compatible services
- [Google Cloud Storage](./providers/gcs.md)
- [Azure Blob Storage](./providers/azure.md)

## Next Steps

- [Configuration Guide](./configuration.md) - Detailed configuration options
- [Migration Guide](./migration.md) - Migrate from local to cloud storage
- [Examples](./examples/) - Pipeline examples with cloud storage
- [Troubleshooting](./troubleshooting.md) - Common issues and solutions
```

#### 2. Provider-Specific Guides

```markdown
# docs/storage/providers/s3.md

# AWS S3 Storage Backend

## Prerequisites

1. S3 bucket created in your AWS account
2. Appropriate IAM permissions
3. AWS credentials configured

## Configuration

### Minimal Configuration
```bash
ARTIFACT_STORAGE_BACKENDS=s3
ARTIFACT_S3_BUCKET=my-artifacts-bucket
```

### Full Configuration
```bash
# Required
ARTIFACT_S3_BUCKET=my-artifacts-bucket

# Optional
ARTIFACT_S3_PREFIX=praxis/artifacts/     # Organize artifacts in bucket
ARTIFACT_S3_REGION=us-west-2            # Specific region
ARTIFACT_S3_ENDPOINT_URL=               # For S3-compatible services
ARTIFACT_S3_PUBLIC_URL_EXPIRY=3600      # Signed URL expiration (seconds)

# Authentication (choose one)
# 1. IAM Role (recommended for EC2/ECS)
# 2. AWS CLI credentials (~/.aws/credentials)
# 3. Environment variables:
AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
```

## IAM Permissions

Create an IAM policy with these permissions:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:PutObject",
        "s3:GetObject",
        "s3:DeleteObject",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::my-artifacts-bucket/*",
        "arn:aws:s3:::my-artifacts-bucket"
      ]
    }
  ]
}
```

## Using with S3-Compatible Services

### MinIO
```bash
ARTIFACT_S3_ENDPOINT_URL=http://localhost:9000
ARTIFACT_S3_BUCKET=artifacts
AWS_ACCESS_KEY_ID=minioadmin
AWS_SECRET_ACCESS_KEY=minioadmin
```

### DigitalOcean Spaces
```bash
ARTIFACT_S3_ENDPOINT_URL=https://nyc3.digitaloceanspaces.com
ARTIFACT_S3_BUCKET=my-space-name
```

## Cost Optimization

1. **Use Lifecycle Policies**
   ```bash
   aws s3api put-bucket-lifecycle-configuration \
     --bucket my-artifacts-bucket \
     --lifecycle-configuration file://lifecycle.json
   ```

2. **Enable Intelligent-Tiering**
   - Automatically moves objects to cheaper storage classes
   - No retrieval fees
   - Ideal for artifacts with unknown access patterns

3. **Set Appropriate Storage Class**
   - Use STANDARD_IA for infrequently accessed artifacts
   - Use GLACIER for long-term archival

## Security Best Practices

1. **Enable Bucket Encryption**
   ```bash
   aws s3api put-bucket-encryption --bucket my-artifacts-bucket \
     --server-side-encryption-configuration '{"Rules": [{"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]}'
   ```

2. **Use IAM Roles Instead of Keys**
   - No credentials in code
   - Automatic rotation
   - Fine-grained permissions

3. **Enable Versioning**
   ```bash
   aws s3api put-bucket-versioning --bucket my-artifacts-bucket \
     --versioning-configuration Status=Enabled
   ```

## Monitoring

1. **CloudWatch Metrics**
   - Monitor upload success/failure rates
   - Track storage costs
   - Alert on errors

2. **S3 Access Logs**
   ```bash
   aws s3api put-bucket-logging --bucket my-artifacts-bucket \
     --bucket-logging-status file://logging.json
   ```
```

#### 3. Configuration Guide

```markdown
# docs/storage/configuration.md

# Storage Configuration Guide

## Environment Variables

### Core Settings

| Variable | Description | Default | Example |
|----------|-------------|---------|---------|
| `ARTIFACT_STORAGE_MODE` | Storage mode: local, cloud, hybrid | local | hybrid |
| `ARTIFACT_STORAGE_BACKENDS` | Comma-separated backend list | local | local,s3 |
| `ARTIFACT_LOCAL_PATH` | Local storage directory | ./artifacts | /data/artifacts |

### Upload Behavior

| Variable | Description | Default | Example |
|----------|-------------|---------|---------|
| `ARTIFACT_UPLOAD_TIMEOUT` | Upload timeout (seconds) | 300 | 600 |
| `ARTIFACT_UPLOAD_RETRY_COUNT` | Number of retry attempts | 3 | 5 |
| `ARTIFACT_UPLOAD_RETRY_DELAY` | Initial retry delay (seconds) | 1.0 | 2.0 |

### Provider-Specific Settings

See provider guides:
- [S3 Configuration](./providers/s3.md#configuration)
- [GCS Configuration](./providers/gcs.md#configuration)
- [Azure Configuration](./providers/azure.md#configuration)

## Configuration Examples

### Development Environment
```bash
# .env.development
ARTIFACT_STORAGE_MODE=local
ARTIFACT_LOCAL_PATH=./dev-artifacts
```

### Staging Environment
```bash
# .env.staging
ARTIFACT_STORAGE_MODE=hybrid
ARTIFACT_STORAGE_BACKENDS=local,s3
ARTIFACT_S3_BUCKET=staging-artifacts
ARTIFACT_S3_PREFIX=staging/
```

### Production Environment
```bash
# .env.production
ARTIFACT_STORAGE_MODE=hybrid
ARTIFACT_STORAGE_BACKENDS=local,s3,gcs
ARTIFACT_S3_BUCKET=prod-artifacts
ARTIFACT_S3_PREFIX=prod/
ARTIFACT_GCS_BUCKET=prod-artifacts-backup
ARTIFACT_UPLOAD_RETRY_COUNT=5
```

## Advanced Configuration

### Multi-Region Setup
```bash
# Primary region
ARTIFACT_S3_BUCKET=artifacts-us-east-1
ARTIFACT_S3_REGION=us-east-1

# For disaster recovery, also configure:
# - S3 Cross-Region Replication
# - Or use multiple backends with different regions
```

### High-Availability Setup
```bash
ARTIFACT_STORAGE_MODE=hybrid
ARTIFACT_STORAGE_BACKENDS=local,s3,gcs,azure
# Configure all three cloud providers for redundancy
```

## Configuration Validation

Run this script to validate your configuration:

```python
# validate_storage_config.py
import os
from src.core.storage import StorageConfig

try:
    config = StorageConfig.from_env()
    print("✓ Configuration is valid!")
    print(f"  Mode: {config.mode}")
    print(f"  Backends: {list(config.backends)}")
except Exception as e:
    print(f"✗ Configuration error: {e}")
```
```

#### 4. Migration Guide

```markdown
# docs/storage/migration.md

# Migration Guide: Local to Cloud Storage

## Pre-Migration Checklist

- [ ] Cloud storage bucket/container created
- [ ] IAM permissions configured
- [ ] Backup of existing local artifacts
- [ ] Test environment available
- [ ] Rollback plan prepared

## Migration Strategies

### 1. Gradual Migration (Recommended)

Start with hybrid mode to maintain local copies:

```bash
# Step 1: Enable hybrid mode
ARTIFACT_STORAGE_MODE=hybrid
ARTIFACT_STORAGE_BACKENDS=local,s3
ARTIFACT_S3_BUCKET=my-artifacts

# Step 2: Run new pipelines (creates both local and cloud)
# Step 3: Migrate existing artifacts (see script below)
# Step 4: Verify all artifacts in cloud
# Step 5: Optionally switch to cloud-only mode
```

### 2. Big Bang Migration

Switch directly to cloud storage:

```bash
# Step 1: Upload all existing artifacts
# Step 2: Switch configuration
ARTIFACT_STORAGE_MODE=cloud
ARTIFACT_STORAGE_BACKENDS=s3
ARTIFACT_S3_BUCKET=my-artifacts

# Step 3: Update all systems to use new configuration
```

## Migration Script

```python
#!/usr/bin/env python3
"""
Migrate existing local artifacts to cloud storage.
"""

import asyncio
import os
from pathlib import Path
from src.core.storage import StorageManager, StorageConfig

async def migrate_artifacts(local_path: str, dry_run: bool = True):
    """Migrate local artifacts to configured cloud storage."""
    
    # Initialize storage manager
    config = StorageConfig.from_env()
    storage_manager = StorageManager(config)
    
    # Get cloud backend
    cloud_backends = [b for b in storage_manager.get_all_backends() 
                      if b.backend_type != "local"]
    
    if not cloud_backends:
        print("No cloud backends configured!")
        return
    
    cloud_backend = cloud_backends[0]
    print(f"Migrating to {cloud_backend.backend_type}")
    
    # Find all artifact files
    artifacts_dir = Path(local_path)
    files_to_migrate = list(artifacts_dir.rglob("*"))
    files_to_migrate = [f for f in files_to_migrate if f.is_file()]
    
    print(f"Found {len(files_to_migrate)} files to migrate")
    
    if dry_run:
        print("DRY RUN - no files will be uploaded")
        for f in files_to_migrate[:10]:  # Show first 10
            print(f"  Would upload: {f}")
        return
    
    # Migrate files
    success = 0
    failed = 0
    
    for file_path in files_to_migrate:
        try:
            # Construct key from relative path
            rel_path = file_path.relative_to(artifacts_dir)
            key = str(rel_path)
            
            # Read file
            content = file_path.read_bytes()
            
            # Upload to cloud
            await cloud_backend.save(key, content)
            success += 1
            
            if success % 100 == 0:
                print(f"Migrated {success} files...")
                
        except Exception as e:
            print(f"Failed to migrate {file_path}: {e}")
            failed += 1
    
    print(f"\nMigration complete!")
    print(f"  Success: {success}")
    print(f"  Failed: {failed}")

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: migrate_artifacts.py <artifacts_dir> [--dry-run]")
        sys.exit(1)
    
    local_path = sys.argv[1]
    dry_run = "--dry-run" in sys.argv
    
    asyncio.run(migrate_artifacts(local_path, dry_run))
```

## Rollback Plan

If issues occur, quickly rollback:

```bash
# 1. Switch back to local-only mode
ARTIFACT_STORAGE_MODE=local

# 2. Artifacts remain available locally
# 3. Investigate and fix issues
# 4. Retry migration when ready
```

## Post-Migration Validation

```python
# validate_migration.py
import asyncio
from src.core.artifact_manager import ArtifactManager

async def validate_migration(task_id: str, filename: str):
    """Validate artifact is accessible from cloud."""
    
    manager = ArtifactManager("./artifacts")
    
    # Try to get URL (will use cloud if available)
    try:
        url = await manager.get_artifact_url(task_id, filename)
        print(f"✓ Artifact accessible: {url}")
        
        # Get metadata to see all locations
        metadata = await manager.get_artifact_metadata(task_id, filename)
        print(f"  Locations: {list(metadata['storage_locations'].keys())}")
        
    except Exception as e:
        print(f"✗ Validation failed: {e}")

# Run validation
asyncio.run(validate_migration("task-123", "results.json"))
```
```

#### 5. Troubleshooting Guide

```markdown
# docs/storage/troubleshooting.md

# Storage Troubleshooting Guide

## Common Issues and Solutions

### 1. "Bucket not found" Error

**Error Message:**
```
StorageConfigurationError: S3 bucket 'my-bucket' does not exist
```

**Solutions:**

1. **Verify bucket exists:**
   ```bash
   aws s3 ls s3://my-bucket
   ```

2. **Check bucket name spelling:**
   ```bash
   echo $ARTIFACT_S3_BUCKET
   ```

3. **Ensure correct region:**
   ```bash
   ARTIFACT_S3_REGION=us-west-2  # Bucket's region
   ```

4. **Create bucket if needed:**
   ```bash
   aws s3 mb s3://my-bucket --region us-east-1
   ```

### 2. "Access Denied" Error

**Error Message:**
```
StoragePermissionError: Permission denied accessing S3
```

**Solutions:**

1. **Check IAM permissions:**
   ```bash
   aws iam get-user-policy --user-name myuser --policy-name S3Access
   ```

2. **Test access manually:**
   ```bash
   echo "test" | aws s3 cp - s3://my-bucket/test.txt
   ```

3. **Use IAM Policy Simulator:**
   - Go to AWS Console > IAM > Policy Simulator
   - Test your policy with s3:PutObject action

4. **For EC2 instances, check role:**
   ```bash
   aws sts get-caller-identity
   ```

### 3. "Upload Queue Full" Error

**Error Message:**
```
StorageError: Upload queue full (10000 items)
```

**Solutions:**

1. **Check queue metrics:**
   ```python
   metrics = upload_queue.get_metrics()
   print(f"Queue size: {metrics['queue_size']}")
   print(f"Failed uploads: {metrics['total_failed']}")
   ```

2. **Increase queue size:**
   ```python
   # In configuration
   MAX_QUEUE_SIZE = 50000
   ```

3. **Check for stuck uploads:**
   - Circuit breaker may be open
   - Network issues preventing uploads

### 4. Slow Upload Performance

**Symptoms:**
- Uploads taking longer than expected
- Pipeline execution slowed down

**Solutions:**

1. **Check upload metrics:**
   ```python
   metrics = upload_queue.get_metrics()
   for backend, stats in metrics['backends'].items():
       print(f"{backend}: {stats['avg_duration']}s average")
   ```

2. **Increase worker count:**
   ```python
   upload_queue = UploadQueue(max_workers=10)  # Default is 5
   ```

3. **Enable compression for large text files:**
   ```bash
   ARTIFACT_COMPRESSION_ENABLED=true
   ARTIFACT_COMPRESSION_MIN_SIZE=1048576  # 1MB
   ```

4. **Use S3 Transfer Acceleration:**
   ```bash
   ARTIFACT_S3_ACCELERATE=true
   ```

### 5. Artifacts Not Appearing in Cloud

**Symptoms:**
- Local artifacts exist but not in cloud
- No error messages

**Debug Steps:**

1. **Check storage mode:**
   ```bash
   echo $ARTIFACT_STORAGE_MODE
   # Should be "cloud" or "hybrid", not "local"
   ```

2. **Verify backend configuration:**
   ```python
   from src.core.storage import get_storage_config
   config = get_storage_config()
   print(f"Backends: {config.backends}")
   ```

3. **Check upload queue status:**
   ```python
   metrics = upload_queue.get_metrics()
   print(f"Pending: {metrics['queue_size']}")
   print(f"Failed: {metrics['total_failed']}")
   ```

4. **Enable debug logging:**
   ```python
   import logging
   logging.getLogger("src.core.storage").setLevel(logging.DEBUG)
   ```

### 6. Authentication Issues

**AWS S3:**
```bash
# Test credentials
aws sts get-caller-identity

# Use specific profile
export AWS_PROFILE=myprofile
```

**Google Cloud:**
```bash
# Test credentials
gcloud auth application-default print-access-token

# Set credentials file
export GOOGLE_APPLICATION_CREDENTIALS=/path/to/key.json
```

**Azure:**
```bash
# Test with Azure CLI
az storage blob list --container-name test

# Use connection string
export ARTIFACT_AZURE_CONNECTION_STRING="..."
```

## Debug Mode

Enable comprehensive debug logging:

```python
# debug_storage.py
import logging
import asyncio
from src.core.storage import StorageConfig, StorageManager

# Enable debug logging
logging.basicConfig(level=logging.DEBUG)

async def debug_storage():
    try:
        # Test configuration
        config = StorageConfig.from_env()
        print(f"✓ Config loaded: {config}")
        
        # Test storage manager
        manager = StorageManager(config)
        print(f"✓ Manager initialized with backends: {[b.backend_type for b in manager.get_all_backends()]}")
        
        # Test save operation
        backend = manager.get_backend()
        result = await backend.save("debug-test.txt", b"debug content")
        print(f"✓ Save successful: {result}")
        
        # Test read operation
        content = await backend.read("debug-test.txt")
        print(f"✓ Read successful: {len(content)} bytes")
        
    except Exception as e:
        print(f"✗ Error: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

asyncio.run(debug_storage())
```

## Getting Help

1. **Check logs:** Look for detailed error messages
2. **Enable debug mode:** Set `LOG_LEVEL=DEBUG`
3. **Search issues:** GitHub issues may have solutions
4. **Community:** Ask in Discord/Slack channel
5. **Support:** Contact support with debug output
```

#### 6. Example Pipelines

```yaml
# examples/pipelines/cloud-storage-demo.yaml

name: cloud-storage-demo
description: Demonstrates cloud storage features

parameters:
  - name: input_file
    type: string
    required: true
    description: Input file to process

steps:
  - name: process_data
    plugin: data-processor
    inputs:
      file: "{{ input_file }}"
    outputs:
      processed_data: processed.json
      
  - name: generate_report
    plugin: report-generator
    inputs:
      data: "{{ process_data.processed_data }}"
    outputs:
      report: report.pdf
      
  - name: share_results
    plugin: result-sharer
    inputs:
      report_file: "{{ generate_report.report }}"
    # This plugin will use get_artifact_url() to generate shareable links
```

```python
# examples/plugins/result_sharer.py

from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext

class ResultSharerPlugin(PluginBase):
    """Example plugin that uses cloud storage URLs."""
    
    async def run(self, context: PipelineContext):
        report_file = context["report_file"]
        
        # Get shareable URL (works with any storage backend)
        share_url = await context.get_artifact_url(
            report_file,
            expires_in=86400  # 24 hours
        )
        
        # Get metadata about where it's stored
        metadata = await context.get_artifact_metadata(report_file)
        
        print(f"Report available at: {share_url}")
        print(f"Stored in: {list(metadata['storage_locations'].keys())}")
        
        # Could send this URL via email, Slack, etc.
        return {
            "share_url": share_url,
            "expires_in": "24 hours",
            "size": metadata["size"],
        }
```

#### 7. API Reference

```markdown
# docs/storage/api-reference.md

# Storage API Reference

## ArtifactManager Methods

### get_artifact_url()

Generate URL to access artifact from storage.

```python
async def get_artifact_url(
    task_id: str,
    filename: str,
    subdir: Optional[str] = None,
    expires_in: Optional[int] = None,
    public: bool = False,
    storage_backend: Optional[str] = None,
    force_refresh: bool = False,
) -> str
```

**Parameters:**
- `task_id`: Task that created the artifact
- `filename`: Name of the artifact file
- `subdir`: Optional subdirectory
- `expires_in`: URL expiration in seconds (for signed URLs)
- `public`: Return public URL if available
- `storage_backend`: Specific backend to use
- `force_refresh`: Bypass URL cache

**Returns:** URL string (https://, file://, etc.)

**Example:**
```python
url = await manager.get_artifact_url(
    "task-123",
    "report.pdf",
    expires_in=3600  # 1 hour
)
```

### get_artifact_metadata()

Get comprehensive metadata about artifact.

```python
async def get_artifact_metadata(
    task_id: str,
    filename: str,
    subdir: Optional[str] = None,
) -> Dict[str, Any]
```

**Returns:**
```python
{
    "size": 1024,
    "created_at": "2024-01-20T10:00:00Z",
    "content_type": "application/pdf",
    "storage_locations": {
        "local": {"path": "/artifacts/task-123/report.pdf"},
        "s3": {"key": "task-123/report.pdf", "etag": "abc123"}
    },
    "checksums": {"etag": "abc123"}
}
```

### get_storage_backends()

List configured storage backends.

```python
def get_storage_backends() -> List[str]
```

**Returns:** List of backend names (e.g., ["local", "s3", "gcs"])

## StorageBackend Protocol

All storage backends implement this interface:

```python
class StorageBackend(Protocol):
    @property
    def backend_type(self) -> str: ...
    
    async def save(
        self,
        key: str,
        content: Union[str, bytes],
        metadata: Optional[Dict[str, str]] = None,
        content_type: Optional[str] = None
    ) -> Dict[str, Any]: ...
    
    async def read(self, key: str) -> bytes: ...
    
    async def exists(self, key: str) -> bool: ...
    
    async def delete(self, key: str) -> bool: ...
    
    async def list(self, prefix: str = "") -> List[str]: ...
    
    async def get_url(
        self,
        key: str,
        expires_in: Optional[int] = None,
        public: bool = False
    ) -> str: ...
    
    async def get_metadata(self, key: str) -> Dict[str, Any]: ...
```

## Configuration Classes

### StorageConfig

Main configuration object:

```python
@dataclass(frozen=True)
class StorageConfig:
    mode: StorageMode  # LOCAL, CLOUD, HYBRID
    backends: FrozenSet[str]
    local_path: str
    upload_timeout: int
    upload_retry_count: int
    # ... backend-specific configs
```

### StorageMode

```python
class StorageMode(Enum):
    LOCAL = "local"   # Local storage only
    CLOUD = "cloud"   # Cloud storage only
    HYBRID = "hybrid" # Both local and cloud
```
```

## Parent/Sub Tasks
- Parent Task: TASK-20250121-01 (Add Cloud Storage Support for Artifacts)
- Dependencies: All implementation tasks should be complete

## Cross-Task Validation
- Documentation must match implemented features
- Examples must actually work
- Configuration values must be accurate
- Error messages in docs must match code

## Implementation Details

### Files to Create

1. **docs/storage/README.md**
   - Overview and quick start
   - Feature highlights
   - Links to detailed guides

2. **docs/storage/configuration.md**
   - Complete configuration reference
   - Environment variable table
   - Example configurations

3. **docs/storage/providers/s3.md**
   - S3-specific setup and configuration
   - IAM permissions
   - Cost optimization

4. **docs/storage/providers/gcs.md**
   - GCS-specific setup
   - Authentication options
   - Best practices

5. **docs/storage/providers/azure.md**
   - Azure-specific setup
   - Authentication methods
   - Tier management

6. **docs/storage/migration.md**
   - Migration strategies
   - Scripts and tools
   - Rollback procedures

7. **docs/storage/troubleshooting.md**
   - Common errors and solutions
   - Debug procedures
   - Getting help

8. **docs/storage/api-reference.md**
   - Complete API documentation
   - Method signatures
   - Usage examples

9. **docs/storage/examples/**
   - Example pipelines
   - Example plugins
   - Configuration templates

### Files to Update

1. **README.md** (main project README)
   - Add cloud storage to feature list
   - Link to storage documentation

2. **.env.example**
   - Add all storage variables with comments
   - Show example configurations

3. **docs/plugins/development.md**
   - Add section on using artifact URLs
   - Show cloud storage integration

### Documentation Standards

1. **Code Examples**
   - Must be tested and working
   - Include imports
   - Show error handling

2. **Configuration Examples**
   - Show minimal and full configs
   - Explain each option
   - Warn about security

3. **Troubleshooting**
   - Start with exact error message
   - Provide multiple solutions
   - Include verification steps

## Notes
- Documentation is as important as code
- Examples should cover common use cases
- Security warnings must be prominent
- Keep language clear and concise
- Update docs with each code change