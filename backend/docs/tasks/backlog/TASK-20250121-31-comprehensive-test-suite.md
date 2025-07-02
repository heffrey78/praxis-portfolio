# TASK-20250121-10 - Add Comprehensive Test Suite
Status: BACKLOG
Priority: HIGH
Assignee: TBD
Created: 2025-01-21
Updated: 2025-01-21

## User Story
As a developer maintaining the storage system
I want comprehensive tests covering all storage scenarios
So that I can confidently make changes without breaking functionality

## Acceptance Criteria
- [ ] Unit tests for all storage backends with 90%+ coverage
- [ ] Integration tests for real cloud providers
- [ ] End-to-end tests for complete artifact workflow
- [ ] Performance benchmarks for upload/download operations
- [ ] Stress tests for concurrent operations
- [ ] Failure injection tests for resilience
- [ ] Mock cloud providers for CI/CD pipeline
- [ ] Test matrix for different configurations
- [ ] Automated test reports with coverage metrics
- [ ] Documentation for running tests locally and in CI

## Gherkin Scenarios
```gherkin
Feature: Comprehensive Storage Testing

Scenario: Unit tests run without cloud access
  Given no internet connection available
  When I run unit tests
  Then all unit tests pass using mocks
  And coverage report shows >90% coverage
  And no real cloud API calls are made

Scenario: Integration tests with real providers
  Given cloud credentials are configured
  When I run integration tests
  Then tests create real cloud resources
  And all operations work correctly
  And resources are cleaned up after tests

Scenario: Concurrent upload stress test
  Given 100 concurrent pipeline executions
  When each saves 10 artifacts
  Then all 1000 artifacts are saved correctly
  And no race conditions occur
  And memory usage stays bounded

Scenario: Network failure resilience
  Given uploads in progress
  When network connection drops
  Then uploads retry with backoff
  And eventually succeed when network returns
  And no data corruption occurs
```

## Testing & Validation Steps

### Test Categories

1. **Unit Tests**
   - [ ] Storage backend protocol compliance
   - [ ] Configuration parsing and validation
   - [ ] Upload queue logic
   - [ ] Middleware chain execution
   - [ ] Error handling scenarios

2. **Integration Tests**
   - [ ] Real S3 operations
   - [ ] Real GCS operations
   - [ ] Real Azure operations
   - [ ] Cross-backend artifact migration
   - [ ] Multi-region operations

3. **End-to-End Tests**
   - [ ] Complete pipeline with artifacts
   - [ ] URL generation and access
   - [ ] Metadata tracking
   - [ ] Cleanup operations

4. **Performance Tests**
   - [ ] Upload speed benchmarks
   - [ ] Download speed benchmarks
   - [ ] Concurrent operation limits
   - [ ] Memory usage under load

5. **Resilience Tests**
   - [ ] Network timeout handling
   - [ ] Partial upload recovery
   - [ ] Circuit breaker activation
   - [ ] Graceful degradation

## Behavioral Contract

### Test Infrastructure
```python
# tests/storage/conftest.py

import os
import pytest
import asyncio
from typing import Generator, AsyncGenerator
from unittest.mock import MagicMock, AsyncMock
import tempfile
from pathlib import Path

from src.core.storage import (
    StorageConfig,
    StorageManager,
    StorageBackend,
    UploadQueue,
)

# Test configuration
TEST_BUCKETS = {
    "s3": "praxis-test-artifacts",
    "gcs": "praxis-test-artifacts", 
    "azure": "praxis-test-artifacts",
}

@pytest.fixture
def temp_storage_dir() -> Generator[Path, None, None]:
    """Temporary directory for local storage tests."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)

@pytest.fixture
def mock_storage_config() -> StorageConfig:
    """Mock storage configuration."""
    return StorageConfig(
        mode=StorageMode.HYBRID,
        backends=frozenset(["local", "s3"]),
        local_path="/tmp/test-artifacts",
    )

@pytest.fixture
def mock_s3_backend() -> MagicMock:
    """Mock S3 storage backend."""
    backend = MagicMock(spec=StorageBackend)
    backend.backend_type = "s3"
    backend.save = AsyncMock(return_value={
        "key": "test.txt",
        "size": 100,
        "etag": "abc123",
    })
    backend.read = AsyncMock(return_value=b"test content")
    backend.exists = AsyncMock(return_value=True)
    backend.get_url = AsyncMock(return_value="https://example.com/signed-url")
    return backend

@pytest.fixture
def real_s3_backend():
    """Real S3 backend for integration tests."""
    if not os.getenv("ARTIFACT_TEST_S3_BUCKET"):
        pytest.skip("S3 integration tests require ARTIFACT_TEST_S3_BUCKET")
    
    from src.core.storage.backends.s3 import S3StorageBackend
    return S3StorageBackend(
        bucket=os.getenv("ARTIFACT_TEST_S3_BUCKET"),
        prefix="tests/",
    )

@pytest.fixture
async def upload_queue(mock_storage_manager) -> AsyncGenerator[UploadQueue, None]:
    """Upload queue for testing."""
    queue = UploadQueue(
        storage_manager=mock_storage_manager,
        max_workers=2,
        max_retries=2,
        retry_delay=0.1,
    )
    yield queue
    await queue.shutdown()

# Markers for test categories
def pytest_configure(config):
    """Register custom markers."""
    config.addinivalue_line("markers", "unit: Unit tests (fast, no external deps)")
    config.addinivalue_line("markers", "integration: Integration tests (requires cloud)")
    config.addinivalue_line("markers", "e2e: End-to-end tests")
    config.addinivalue_line("markers", "performance: Performance benchmarks")
    config.addinivalue_line("markers", "stress: Stress tests")
```

### Comprehensive Test Suite
```python
# tests/storage/test_storage_backends.py

import pytest
import asyncio
from typing import Type
import time

from src.core.storage import StorageBackend, StorageError, StorageNotFoundError

@pytest.mark.unit
class TestStorageBackendProtocol:
    """Test all backends implement the protocol correctly."""
    
    @pytest.mark.parametrize("backend_class,config", [
        ("LocalStorageBackend", {"base_path": "/tmp"}),
        ("S3StorageBackend", {"bucket": "test"}),
        ("GCSStorageBackend", {"bucket": "test"}),
        ("AzureStorageBackend", {"container": "test", "storage_account": "test"}),
    ])
    async def test_backend_protocol_compliance(self, backend_class: str, config: dict):
        """Test backend implements all required methods."""
        # Import backend class
        if backend_class == "LocalStorageBackend":
            from src.core.storage.backends.local import LocalStorageBackend
            cls = LocalStorageBackend
        elif backend_class == "S3StorageBackend":
            pytest.importorskip("boto3")
            from src.core.storage.backends.s3 import S3StorageBackend
            cls = S3StorageBackend
        elif backend_class == "GCSStorageBackend":
            pytest.importorskip("google.cloud.storage")
            from src.core.storage.backends.gcs import GCSStorageBackend
            cls = GCSStorageBackend
        else:
            pytest.importorskip("azure.storage.blob")
            from src.core.storage.backends.azure import AzureStorageBackend
            cls = AzureStorageBackend
        
        # Verify class has all required methods
        required_methods = [
            'backend_type', 'save', 'read', 'exists',
            'delete', 'list', 'get_url', 'get_metadata'
        ]
        
        for method in required_methods:
            assert hasattr(cls, method), f"{backend_class} missing {method}"

@pytest.mark.unit
class TestStorageConfiguration:
    """Test configuration parsing and validation."""
    
    def test_parse_env_defaults(self):
        """Test default configuration values."""
        with patch.dict(os.environ, {}, clear=True):
            config = StorageConfig.from_env(load_dotenv=False)
            
            assert config.mode == StorageMode.LOCAL
            assert config.backends == frozenset(["local"])
            assert config.upload_retry_count == 3
    
    def test_parse_hybrid_mode(self):
        """Test hybrid mode configuration."""
        with patch.dict(os.environ, {
            "ARTIFACT_STORAGE_MODE": "hybrid",
            "ARTIFACT_STORAGE_BACKENDS": "local,s3,gcs",
            "ARTIFACT_S3_BUCKET": "test-s3",
            "ARTIFACT_GCS_BUCKET": "test-gcs",
        }):
            config = StorageConfig.from_env(load_dotenv=False)
            
            assert config.mode == StorageMode.HYBRID
            assert config.backends == frozenset(["local", "s3", "gcs"])
            assert config.s3_config.bucket == "test-s3"
            assert config.gcs_config.bucket == "test-gcs"
    
    def test_invalid_configuration(self):
        """Test configuration validation."""
        with patch.dict(os.environ, {
            "ARTIFACT_STORAGE_BACKENDS": "s3",
            # Missing required S3 bucket
        }):
            with pytest.raises(StorageConfigurationError) as exc:
                StorageConfig.from_env(load_dotenv=False)
            
            assert "ARTIFACT_S3_BUCKET is required" in str(exc.value)

@pytest.mark.integration
class TestS3Integration:
    """Integration tests with real S3."""
    
    async def test_s3_upload_download_cycle(self, real_s3_backend):
        """Test complete upload/download cycle with S3."""
        test_key = f"test-{time.time()}.txt"
        test_content = b"Integration test content"
        
        try:
            # Upload
            result = await real_s3_backend.save(test_key, test_content)
            assert result["size"] == len(test_content)
            assert "etag" in result
            
            # Verify exists
            assert await real_s3_backend.exists(test_key)
            
            # Download
            downloaded = await real_s3_backend.read(test_key)
            assert downloaded == test_content
            
            # Get metadata
            metadata = await real_s3_backend.get_metadata(test_key)
            assert metadata["size"] == len(test_content)
            
            # Generate URL
            url = await real_s3_backend.get_url(test_key, expires_in=300)
            assert url.startswith("https://")
            assert "X-Amz-Expires=300" in url
            
        finally:
            # Cleanup
            await real_s3_backend.delete(test_key)
    
    async def test_s3_large_file_multipart(self, real_s3_backend):
        """Test multipart upload for large files."""
        test_key = f"large-{time.time()}.bin"
        # Create 10MB of data
        test_content = b"x" * (10 * 1024 * 1024)
        
        try:
            start_time = time.time()
            result = await real_s3_backend.save(test_key, test_content)
            upload_time = time.time() - start_time
            
            assert result["size"] == len(test_content)
            print(f"10MB upload took {upload_time:.2f}s")
            
            # Verify
            assert await real_s3_backend.exists(test_key)
            
        finally:
            await real_s3_backend.delete(test_key)

@pytest.mark.e2e
class TestEndToEnd:
    """End-to-end tests with full artifact flow."""
    
    async def test_pipeline_artifact_flow(self, artifact_manager, pipeline_context):
        """Test complete artifact flow through pipeline."""
        # Save artifact through context
        await pipeline_context.save_artifact(
            "results.json",
            {"status": "success", "count": 42},
            subdir="output"
        )
        
        # Get URL through artifact manager
        url = await artifact_manager.get_artifact_url(
            pipeline_context.task_id,
            "results.json",
            subdir="output",
            expires_in=3600
        )
        
        assert url is not None
        assert "results.json" in url
        
        # Get metadata
        metadata = await artifact_manager.get_artifact_metadata(
            pipeline_context.task_id,
            "results.json",
            subdir="output"
        )
        
        assert metadata["size"] > 0
        assert "local" in metadata["storage_locations"]

@pytest.mark.performance
class TestPerformance:
    """Performance benchmarks."""
    
    async def test_upload_speed_benchmark(self, real_s3_backend):
        """Benchmark upload speeds."""
        sizes = [1, 10, 50]  # MB
        results = {}
        
        for size_mb in sizes:
            test_key = f"perf-{size_mb}mb-{time.time()}.bin"
            test_content = b"x" * (size_mb * 1024 * 1024)
            
            try:
                start = time.time()
                await real_s3_backend.save(test_key, test_content)
                duration = time.time() - start
                
                speed_mbps = size_mb / duration
                results[f"{size_mb}MB"] = {
                    "duration": f"{duration:.2f}s",
                    "speed": f"{speed_mbps:.2f} MB/s"
                }
                
            finally:
                await real_s3_backend.delete(test_key)
        
        print(f"Upload speed results: {results}")
        
        # Assert reasonable performance
        assert all(float(r["speed"].split()[0]) > 1.0 for r in results.values())

@pytest.mark.stress
class TestStress:
    """Stress tests for concurrent operations."""
    
    async def test_concurrent_uploads(self, storage_manager):
        """Test many concurrent uploads."""
        num_files = 100
        
        async def upload_file(index: int):
            backend = storage_manager.get_backend()
            key = f"stress/file-{index}.txt"
            content = f"Stress test content {index}".encode()
            return await backend.save(key, content)
        
        # Upload all files concurrently
        start = time.time()
        tasks = [upload_file(i) for i in range(num_files)]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        duration = time.time() - start
        
        # Check results
        errors = [r for r in results if isinstance(r, Exception)]
        assert len(errors) == 0, f"Upload errors: {errors}"
        
        print(f"Uploaded {num_files} files in {duration:.2f}s")
        
        # Cleanup
        backend = storage_manager.get_backend()
        cleanup_tasks = [
            backend.delete(f"stress/file-{i}.txt")
            for i in range(num_files)
        ]
        await asyncio.gather(*cleanup_tasks, return_exceptions=True)

# tests/storage/test_resilience.py

@pytest.mark.unit
class TestResilience:
    """Test error handling and resilience."""
    
    async def test_network_timeout_retry(self, mock_s3_backend, upload_queue):
        """Test retry on network timeout."""
        # First two calls timeout, third succeeds
        mock_s3_backend.save.side_effect = [
            asyncio.TimeoutError("Network timeout"),
            asyncio.TimeoutError("Network timeout"),
            {"key": "test.txt", "etag": "success"}
        ]
        
        # Queue upload
        task_id = await upload_queue.enqueue(
            backend="s3",
            key="test.txt",
            content=b"test"
        )
        
        # Wait for retries
        await asyncio.sleep(1.0)
        
        # Should eventually succeed
        status = upload_queue.get_status(task_id)
        assert status.status == UploadStatus.COMPLETED
        assert mock_s3_backend.save.call_count == 3
    
    async def test_circuit_breaker_activation(self, mock_s3_backend, upload_queue):
        """Test circuit breaker prevents cascading failures."""
        # Always fail
        mock_s3_backend.save.side_effect = Exception("Service unavailable")
        
        # Queue many uploads
        for i in range(15):
            await upload_queue.enqueue(
                backend="s3",
                key=f"test{i}.txt",
                content=b"test"
            )
        
        # Wait for processing
        await asyncio.sleep(2.0)
        
        # Check circuit breaker activated
        metrics = upload_queue.get_metrics()
        assert metrics["circuit_breakers"]["s3"]["is_open"]
        
        # Later uploads should fail fast
        assert metrics["total_failed"] >= 10
```

### Test Utilities
```python
# tests/storage/utils.py

import asyncio
import random
from contextlib import asynccontextmanager
from typing import AsyncIterator

class NetworkFailureSimulator:
    """Simulate network failures for testing."""
    
    def __init__(self, failure_rate: float = 0.1):
        self.failure_rate = failure_rate
        self.enabled = False
    
    async def __aenter__(self):
        self.enabled = True
        return self
    
    async def __aexit__(self, *args):
        self.enabled = False
    
    async def maybe_fail(self):
        """Randomly fail based on failure rate."""
        if self.enabled and random.random() < self.failure_rate:
            raise asyncio.TimeoutError("Simulated network failure")

@asynccontextmanager
async def measure_performance() -> AsyncIterator[dict]:
    """Measure performance metrics during test."""
    import psutil
    import time
    
    process = psutil.Process()
    start_time = time.time()
    start_memory = process.memory_info().rss / 1024 / 1024  # MB
    
    metrics = {}
    yield metrics
    
    end_time = time.time()
    end_memory = process.memory_info().rss / 1024 / 1024  # MB
    
    metrics.update({
        "duration": end_time - start_time,
        "memory_start_mb": start_memory,
        "memory_end_mb": end_memory,
        "memory_delta_mb": end_memory - start_memory,
    })
```

### Test Configuration
```ini
# pytest.ini

[tool:pytest]
minversion = 6.0
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*

# Markers
markers =
    unit: Unit tests (no external dependencies)
    integration: Integration tests (requires cloud providers)
    e2e: End-to-end tests
    performance: Performance benchmarks
    stress: Stress tests
    slow: Slow tests (>5s)

# Coverage
addopts = 
    --cov=src
    --cov-report=term-missing
    --cov-report=html
    --cov-fail-under=90

# Asyncio
asyncio_mode = auto

# Timeout
timeout = 300
timeout_method = thread

# Output
console_output_style = progress
```

## Parent/Sub Tasks
- Parent Task: TASK-20250121-01 (Add Cloud Storage Support for Artifacts)
- Dependencies: All previous implementation tasks

## Cross-Task Validation
- Tests must cover all implemented features
- Must work in CI/CD environment
- Performance benchmarks establish baselines
- Stress tests validate production readiness

## Implementation Details

### Files to Create

1. **tests/storage/conftest.py**
   - Shared test fixtures
   - Mock factories
   - Test configuration

2. **tests/storage/test_storage_backends.py**
   - Backend protocol tests
   - Mock backend tests
   - Integration tests per backend

3. **tests/storage/test_upload_queue.py**
   - Queue logic tests
   - Retry mechanism tests
   - Circuit breaker tests

4. **tests/storage/test_configuration.py**
   - Configuration parsing tests
   - Validation tests
   - Environment variable tests

5. **tests/storage/test_resilience.py**
   - Network failure tests
   - Retry logic tests
   - Graceful degradation tests

6. **tests/storage/test_performance.py**
   - Upload/download benchmarks
   - Concurrent operation tests
   - Memory usage tests

7. **tests/storage/utils.py**
   - Test utilities
   - Failure simulators
   - Performance helpers

### CI/CD Integration

```yaml
# .github/workflows/test-storage.yml

name: Storage Tests

on: [push, pull_request]

jobs:
  unit-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          pip install poetry
          poetry install --with dev --all-extras
      
      - name: Run unit tests
        run: |
          poetry run pytest tests/storage -m unit -v
      
      - name: Upload coverage
        uses: codecov/codecov-action@v3

  integration-tests:
    runs-on: ubuntu-latest
    if: github.event_name == 'push'
    steps:
      - uses: actions/checkout@v3
      
      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v2
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-region: us-east-1
      
      - name: Run integration tests
        env:
          ARTIFACT_TEST_S3_BUCKET: ${{ secrets.TEST_S3_BUCKET }}
        run: |
          poetry run pytest tests/storage -m integration -v
```

### Local Testing Guide

```markdown
## Running Storage Tests Locally

### Unit Tests (No Cloud Required)
```bash
# Run all unit tests
pytest tests/storage -m unit

# Run with coverage
pytest tests/storage -m unit --cov=src.core.storage

# Run specific test file
pytest tests/storage/test_configuration.py
```

### Integration Tests (Cloud Access Required)

1. **AWS S3**
   ```bash
   export ARTIFACT_TEST_S3_BUCKET=your-test-bucket
   export AWS_PROFILE=test-profile
   pytest tests/storage -m integration -k s3
   ```

2. **Google Cloud Storage**
   ```bash
   export ARTIFACT_TEST_GCS_BUCKET=your-test-bucket
   export GOOGLE_APPLICATION_CREDENTIALS=/path/to/key.json
   pytest tests/storage -m integration -k gcs
   ```

3. **Azure Storage**
   ```bash
   export ARTIFACT_TEST_AZURE_CONTAINER=your-test-container
   export ARTIFACT_AZURE_CONNECTION_STRING="..."
   pytest tests/storage -m integration -k azure
   ```

### Performance Tests
```bash
# Run benchmarks
pytest tests/storage -m performance -v

# Run stress tests (takes longer)
pytest tests/storage -m stress -v
```

### Using Test Emulators

1. **LocalStack for S3**
   ```bash
   docker run -d -p 4566:4566 localstack/localstack
   export ARTIFACT_S3_ENDPOINT_URL=http://localhost:4566
   ```

2. **Azurite for Azure**
   ```bash
   docker run -d -p 10000:10000 mcr.microsoft.com/azure-storage/azurite
   ```

3. **GCS Emulator**
   ```bash
   docker run -d -p 9023:9023 fsouza/fake-gcs-server
   ```
```

## Notes
- Unit tests must not require internet or cloud access
- Integration tests should clean up all resources
- Performance baselines help detect regressions
- Stress tests validate production readiness
- Mock providers enable fast CI/CD pipelines