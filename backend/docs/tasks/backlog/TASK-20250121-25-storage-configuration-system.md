# TASK-20250121-04 - Implement Configuration System via Environment Variables
Status: BACKLOG
Priority: HIGH
Assignee: TBD
Created: 2025-01-21
Updated: 2025-01-21

## User Story
As a developer setting up Praxis
I want to configure cloud storage with simple environment variables
So that I can quickly enable cloud storage without code changes

## Acceptance Criteria
- [ ] Configuration loads from environment variables on startup
- [ ] Validation provides clear errors for invalid configurations
- [ ] Support for .env file loading in development
- [ ] All storage backends can be configured via environment
- [ ] Configuration can be overridden programmatically
- [ ] Sensible defaults for all optional settings
- [ ] Configuration is immutable after initialization
- [ ] No secrets/credentials logged even in debug mode
- [ ] Support for multiple backend configurations simultaneously
- [ ] Backward compatible - works without any configuration

## Gherkin Scenarios
```gherkin
Feature: Storage Configuration System

Scenario: Default configuration with no environment variables
  Given no ARTIFACT_* environment variables are set
  When the storage system initializes
  Then storage mode is "local"
  And local storage path is "./artifacts"
  And only local backend is available

Scenario: Configure S3 storage via environment
  Given environment variables:
    | ARTIFACT_STORAGE_MODE | cloud |
    | ARTIFACT_STORAGE_BACKENDS | s3 |
    | ARTIFACT_S3_BUCKET | my-bucket |
  When the storage system initializes
  Then storage mode is "cloud"
  And S3 backend is configured with bucket "my-bucket"
  And configuration is valid

Scenario: Invalid configuration shows helpful error
  Given ARTIFACT_STORAGE_BACKENDS="s3"
  And ARTIFACT_S3_BUCKET is not set
  When the storage system initializes
  Then ConfigurationError is raised
  And error message includes "ARTIFACT_S3_BUCKET is required"
  And error message shows example configuration

Scenario: Hybrid mode configuration
  Given environment variables:
    | ARTIFACT_STORAGE_MODE | hybrid |
    | ARTIFACT_STORAGE_BACKENDS | local,s3 |
    | ARTIFACT_S3_BUCKET | my-bucket |
  When the storage system initializes
  Then both local and S3 backends are available
  And artifacts will be saved to both locations

Scenario: Configuration from .env file
  Given a .env file contains "ARTIFACT_S3_BUCKET=test-bucket"
  When the application starts in development mode
  Then the configuration loads from .env file
  And S3 bucket is set to "test-bucket"
```

## Testing & Validation Steps

### Unit Tests
- [ ] Test configuration parsing from environment variables
- [ ] Test validation catches missing required fields
- [ ] Test validation catches invalid values
- [ ] Test default values are applied correctly
- [ ] Test configuration immutability after creation
- [ ] Test sensitive values are not included in string representation
- [ ] Test backend-specific configuration parsing
- [ ] Test configuration override mechanism
- [ ] Test .env file loading

### Integration Tests
- [ ] Configuration changes are picked up on restart
- [ ] Invalid configuration prevents startup
- [ ] Multiple backends can be configured together
- [ ] Configuration works with actual storage backends

### Security Tests
- [ ] Credentials are never logged
- [ ] Configuration string representation masks sensitive values
- [ ] Error messages don't expose sensitive information

## Behavioral Contract

### Configuration Loading Flow
```python
# src/core/storage/config_loader.py

import os
from pathlib import Path
from typing import Dict, Any, Optional, Set
import logging
from dataclasses import dataclass, field, asdict

logger = logging.getLogger(__name__)

class ConfigurationLoader:
    """Loads and validates storage configuration."""
    
    # Sensitive keys that should be masked in logs
    SENSITIVE_KEYS = {
        'ARTIFACT_S3_ACCESS_KEY_ID',
        'ARTIFACT_S3_SECRET_ACCESS_KEY',
        'ARTIFACT_AZURE_STORAGE_KEY',
        'ARTIFACT_GCS_CREDENTIALS_PATH',
    }
    
    @classmethod
    def load_from_env(cls, env_prefix: str = "ARTIFACT_") -> Dict[str, Any]:
        """Load all configuration from environment variables."""
        config = {}
        
        # Load all ARTIFACT_* variables
        for key, value in os.environ.items():
            if key.startswith(env_prefix):
                # Remove prefix and lowercase
                config_key = key[len(env_prefix):].lower()
                config[config_key] = value
                
                # Log configuration (mask sensitive values)
                if key in cls.SENSITIVE_KEYS:
                    logger.debug(f"Loaded config: {key}=***MASKED***")
                else:
                    logger.debug(f"Loaded config: {key}={value}")
        
        return config
    
    @classmethod
    def load_from_dotenv(cls, path: Optional[Path] = None) -> None:
        """Load configuration from .env file if it exists."""
        try:
            from dotenv import load_dotenv
            
            if path and path.exists():
                load_dotenv(path)
                logger.info(f"Loaded configuration from {path}")
            else:
                # Try default locations
                for env_file in ['.env', '.env.local']:
                    env_path = Path(env_file)
                    if env_path.exists():
                        load_dotenv(env_path)
                        logger.info(f"Loaded configuration from {env_file}")
                        break
        except ImportError:
            logger.debug("python-dotenv not installed, skipping .env file loading")
```

### Complete Configuration System
```python
# src/core/storage/config.py (expanded)

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import List, Optional, Dict, Any, FrozenSet
import os

from .config_loader import ConfigurationLoader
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

@dataclass(frozen=True)
class StorageConfig:
    """Main storage configuration (immutable)."""
    mode: StorageMode = StorageMode.LOCAL
    backends: FrozenSet[str] = field(default_factory=lambda: frozenset(["local"]))
    local_path: str = "./artifacts"
    upload_timeout: int = 300
    upload_retry_count: int = 3
    upload_retry_delay: float = 1.0
    compression_enabled: bool = False
    compression_min_size: int = 1048576  # 1MB
    
    # Backend-specific configs
    s3_config: Optional["S3StorageConfig"] = None
    gcs_config: Optional["GCSStorageConfig"] = None
    azure_config: Optional["AzureStorageConfig"] = None
    
    def __post_init__(self):
        """Validate configuration after initialization."""
        # Validate backends based on mode
        if self.mode == StorageMode.LOCAL and self.backends != frozenset(["local"]):
            raise StorageConfigurationError(
                f"Local mode can only use 'local' backend, got: {self.backends}"
            )
        
        if self.mode == StorageMode.CLOUD and "local" in self.backends:
            raise StorageConfigurationError(
                "Cloud mode cannot include 'local' backend"
            )
        
        if self.mode == StorageMode.HYBRID and len(self.backends) < 2:
            raise StorageConfigurationError(
                "Hybrid mode requires at least 2 backends"
            )
        
        # Validate backend-specific configs exist
        if "s3" in self.backends and not self.s3_config:
            raise StorageConfigurationError(
                "S3 backend requires S3 configuration"
            )
        
        if "gcs" in self.backends and not self.gcs_config:
            raise StorageConfigurationError(
                "GCS backend requires GCS configuration"
            )
        
        if "azure" in self.backends and not self.azure_config:
            raise StorageConfigurationError(
                "Azure backend requires Azure configuration"
            )
    
    @classmethod
    def from_env(cls, load_dotenv: bool = True) -> "StorageConfig":
        """Create configuration from environment variables."""
        if load_dotenv:
            ConfigurationLoader.load_from_dotenv()
        
        env_config = ConfigurationLoader.load_from_env()
        
        # Parse basic settings
        mode = StorageMode.from_string(env_config.get("storage_mode", "local"))
        
        # Parse backends
        backends_str = env_config.get("storage_backends", "local")
        backends = frozenset(b.strip() for b in backends_str.split(",") if b.strip())
        
        if not backends:
            raise StorageConfigurationError(
                "ARTIFACT_STORAGE_BACKENDS must specify at least one backend"
            )
        
        # Validate backends
        valid_backends = {"local", "s3", "gcs", "azure"}
        invalid = backends - valid_backends
        if invalid:
            raise StorageConfigurationError(
                f"Unknown storage backends: {invalid}. "
                f"Valid options: {sorted(valid_backends)}"
            )
        
        # Parse backend-specific configs
        s3_config = None
        if "s3" in backends:
            s3_config = S3StorageConfig.from_env_dict(env_config)
        
        gcs_config = None
        if "gcs" in backends:
            gcs_config = GCSStorageConfig.from_env_dict(env_config)
        
        azure_config = None
        if "azure" in backends:
            azure_config = AzureStorageConfig.from_env_dict(env_config)
        
        return cls(
            mode=mode,
            backends=backends,
            local_path=env_config.get("local_path", "./artifacts"),
            upload_timeout=int(env_config.get("upload_timeout", "300")),
            upload_retry_count=int(env_config.get("upload_retry_count", "3")),
            upload_retry_delay=float(env_config.get("upload_retry_delay", "1.0")),
            compression_enabled=env_config.get("compression_enabled", "false").lower() == "true",
            compression_min_size=int(env_config.get("compression_min_size", "1048576")),
            s3_config=s3_config,
            gcs_config=gcs_config,
            azure_config=azure_config,
        )
    
    def get_backend_config(self, backend_type: str) -> Dict[str, Any]:
        """Get configuration for specific backend."""
        if backend_type == "local":
            return {"base_path": self.local_path}
        elif backend_type == "s3" and self.s3_config:
            return asdict(self.s3_config)
        elif backend_type == "gcs" and self.gcs_config:
            return asdict(self.gcs_config)
        elif backend_type == "azure" and self.azure_config:
            return asdict(self.azure_config)
        else:
            raise StorageConfigurationError(
                f"No configuration found for backend: {backend_type}"
            )
    
    def __str__(self) -> str:
        """String representation with sensitive values masked."""
        # Create a safe dict for display
        safe_dict = {
            "mode": self.mode.value,
            "backends": list(self.backends),
            "local_path": self.local_path,
            "upload_timeout": self.upload_timeout,
            "upload_retry_count": self.upload_retry_count,
        }
        
        # Add backend info without sensitive data
        if self.s3_config:
            safe_dict["s3_bucket"] = self.s3_config.bucket
        if self.gcs_config:
            safe_dict["gcs_bucket"] = self.gcs_config.bucket
        if self.azure_config:
            safe_dict["azure_container"] = self.azure_config.container
        
        return f"StorageConfig({safe_dict})"

@dataclass(frozen=True)
class S3StorageConfig:
    """S3-specific configuration (immutable)."""
    bucket: str
    prefix: str = ""
    region: Optional[str] = None
    endpoint_url: Optional[str] = None
    public_url_expiry: int = 3600
    use_accelerate_endpoint: bool = False
    
    # Credentials (optional - prefer IAM roles)
    access_key_id: Optional[str] = field(default=None, repr=False)
    secret_access_key: Optional[str] = field(default=None, repr=False)
    session_token: Optional[str] = field(default=None, repr=False)
    
    def __post_init__(self):
        """Validate S3 configuration."""
        if not self.bucket:
            raise StorageConfigurationError(
                "S3 bucket name is required. Set ARTIFACT_S3_BUCKET environment variable."
            )
        
        # Validate bucket name (basic checks)
        if len(self.bucket) < 3 or len(self.bucket) > 63:
            raise StorageConfigurationError(
                f"S3 bucket name must be 3-63 characters long, got: {self.bucket}"
            )
        
        if not self.bucket.replace("-", "").replace(".", "").isalnum():
            raise StorageConfigurationError(
                f"S3 bucket name contains invalid characters: {self.bucket}"
            )
    
    @classmethod
    def from_env_dict(cls, env_dict: Dict[str, str]) -> "S3StorageConfig":
        """Create from environment dictionary."""
        bucket = env_dict.get("s3_bucket", "")
        if not bucket:
            raise StorageConfigurationError(
                "ARTIFACT_S3_BUCKET is required for S3 storage.\n"
                "Example: ARTIFACT_S3_BUCKET=my-artifacts-bucket"
            )
        
        return cls(
            bucket=bucket,
            prefix=env_dict.get("s3_prefix", ""),
            region=env_dict.get("s3_region"),
            endpoint_url=env_dict.get("s3_endpoint_url"),
            public_url_expiry=int(env_dict.get("s3_public_url_expiry", "3600")),
            use_accelerate_endpoint=env_dict.get("s3_accelerate", "false").lower() == "true",
            access_key_id=env_dict.get("s3_access_key_id"),
            secret_access_key=env_dict.get("s3_secret_access_key"),
            session_token=env_dict.get("s3_session_token"),
        )

@dataclass(frozen=True)
class GCSStorageConfig:
    """Google Cloud Storage configuration (immutable)."""
    bucket: str
    prefix: str = ""
    project_id: Optional[str] = None
    credentials_path: Optional[str] = field(default=None, repr=False)
    public_url_expiry: int = 3600
    
    @classmethod
    def from_env_dict(cls, env_dict: Dict[str, str]) -> "GCSStorageConfig":
        """Create from environment dictionary."""
        bucket = env_dict.get("gcs_bucket", "")
        if not bucket:
            raise StorageConfigurationError(
                "ARTIFACT_GCS_BUCKET is required for GCS storage.\n"
                "Example: ARTIFACT_GCS_BUCKET=my-gcs-bucket"
            )
        
        return cls(
            bucket=bucket,
            prefix=env_dict.get("gcs_prefix", ""),
            project_id=env_dict.get("gcs_project_id"),
            credentials_path=env_dict.get("gcs_credentials_path"),
            public_url_expiry=int(env_dict.get("gcs_public_url_expiry", "3600")),
        )

@dataclass(frozen=True)
class AzureStorageConfig:
    """Azure Blob Storage configuration (immutable)."""
    container: str
    storage_account: str
    prefix: str = ""
    connection_string: Optional[str] = field(default=None, repr=False)
    storage_key: Optional[str] = field(default=None, repr=False)
    sas_token: Optional[str] = field(default=None, repr=False)
    public_url_expiry: int = 3600
    
    @classmethod
    def from_env_dict(cls, env_dict: Dict[str, str]) -> "AzureStorageConfig":
        """Create from environment dictionary."""
        container = env_dict.get("azure_container", "")
        storage_account = env_dict.get("azure_storage_account", "")
        
        if not container:
            raise StorageConfigurationError(
                "ARTIFACT_AZURE_CONTAINER is required for Azure storage.\n"
                "Example: ARTIFACT_AZURE_CONTAINER=my-container"
            )
        
        if not storage_account and not env_dict.get("azure_connection_string"):
            raise StorageConfigurationError(
                "ARTIFACT_AZURE_STORAGE_ACCOUNT or ARTIFACT_AZURE_CONNECTION_STRING required.\n"
                "Example: ARTIFACT_AZURE_STORAGE_ACCOUNT=myaccount"
            )
        
        return cls(
            container=container,
            storage_account=storage_account,
            prefix=env_dict.get("azure_prefix", ""),
            connection_string=env_dict.get("azure_connection_string"),
            storage_key=env_dict.get("azure_storage_key"),
            sas_token=env_dict.get("azure_sas_token"),
            public_url_expiry=int(env_dict.get("azure_public_url_expiry", "3600")),
        )
```

### Integration with Application
```python
# src/core/storage/__init__.py (updated)

# Singleton configuration instance
_storage_config: Optional[StorageConfig] = None

def get_storage_config() -> StorageConfig:
    """Get the global storage configuration."""
    global _storage_config
    if _storage_config is None:
        _storage_config = StorageConfig.from_env()
    return _storage_config

def set_storage_config(config: StorageConfig) -> None:
    """Override storage configuration (for testing)."""
    global _storage_config
    _storage_config = config

def reset_storage_config() -> None:
    """Reset configuration (for testing)."""
    global _storage_config
    _storage_config = None
```

## Parent/Sub Tasks
- Parent Task: TASK-20250121-01 (Add Cloud Storage Support for Artifacts)
- Dependencies: TASK-20250121-02 (Storage Backend Abstraction)

## Cross-Task Validation
- Configuration must work with all storage backends
- Must integrate with StorageManager initialization
- Error messages must be helpful and actionable
- Must not break existing local-only setups

## Implementation Details

### Files to Create

1. **src/core/storage/config_loader.py**
   - ConfigurationLoader class as shown above
   - Handles environment variable loading
   - Masks sensitive values in logs

2. **tests/test_storage_configuration.py**
   - Comprehensive configuration tests
   - Mock environment variables
   - Test all validation scenarios

### Files to Modify

1. **src/core/storage/config.py**
   - Expand with complete implementation shown above
   - Add backend-specific configuration classes
   - Implement validation and immutability

2. **src/core/storage/__init__.py**
   - Add configuration singleton functions
   - Export configuration classes

3. **src/core/dependency_container.py**
   - Initialize storage with configuration:
   ```python
   from src.core.storage import get_storage_config, StorageManager
   
   def _init_storage_manager(self) -> StorageManager:
       """Initialize storage manager with configuration."""
       config = get_storage_config()
       return StorageManager(config)
   ```

4. **.env.example**
   - Add comprehensive examples:
   ```bash
   # Storage Mode: local, cloud, or hybrid
   ARTIFACT_STORAGE_MODE=local
   
   # Backends to use (comma-separated)
   ARTIFACT_STORAGE_BACKENDS=local
   
   # Local Storage
   ARTIFACT_LOCAL_PATH=./artifacts
   
   # S3 Configuration
   # ARTIFACT_STORAGE_MODE=cloud
   # ARTIFACT_STORAGE_BACKENDS=s3
   # ARTIFACT_S3_BUCKET=my-artifacts-bucket
   # ARTIFACT_S3_PREFIX=praxis/
   # ARTIFACT_S3_REGION=us-east-1
   # ARTIFACT_S3_PUBLIC_URL_EXPIRY=3600
   
   # GCS Configuration
   # ARTIFACT_GCS_BUCKET=my-gcs-bucket
   # ARTIFACT_GCS_PREFIX=praxis/
   # ARTIFACT_GCS_PROJECT_ID=my-project
   
   # Azure Configuration
   # ARTIFACT_AZURE_CONTAINER=my-container
   # ARTIFACT_AZURE_STORAGE_ACCOUNT=myaccount
   # ARTIFACT_AZURE_PREFIX=praxis/
   
   # Upload Settings
   ARTIFACT_UPLOAD_TIMEOUT=300
   ARTIFACT_UPLOAD_RETRY_COUNT=3
   ARTIFACT_UPLOAD_RETRY_DELAY=1.0
   
   # Compression (for future use)
   ARTIFACT_COMPRESSION_ENABLED=false
   ARTIFACT_COMPRESSION_MIN_SIZE=1048576
   ```

5. **pyproject.toml**
   - Add python-dotenv as optional dependency:
   ```toml
   [tool.poetry.dependencies]
   python-dotenv = {version = "^1.0.0", optional = true}
   
   [tool.poetry.extras]
   dev = ["python-dotenv"]
   ```

### Error Message Examples

```python
# Missing required configuration
StorageConfigurationError: ARTIFACT_S3_BUCKET is required for S3 storage.
Example: ARTIFACT_S3_BUCKET=my-artifacts-bucket

You can set this via:
1. Environment variable: export ARTIFACT_S3_BUCKET=my-bucket
2. .env file: ARTIFACT_S3_BUCKET=my-bucket
3. Or switch to local storage: ARTIFACT_STORAGE_BACKENDS=local

# Invalid configuration combination
StorageConfigurationError: Cloud mode cannot include 'local' backend.
Current backends: ['local', 's3']

For cloud-only storage use:
  ARTIFACT_STORAGE_MODE=cloud
  ARTIFACT_STORAGE_BACKENDS=s3

For hybrid storage (local + cloud) use:
  ARTIFACT_STORAGE_MODE=hybrid
  ARTIFACT_STORAGE_BACKENDS=local,s3

# Invalid backend
StorageConfigurationError: Unknown storage backends: {'invalid'}.
Valid options: ['azure', 'gcs', 'local', 's3']

Example configurations:
  ARTIFACT_STORAGE_BACKENDS=local
  ARTIFACT_STORAGE_BACKENDS=s3
  ARTIFACT_STORAGE_BACKENDS=local,s3,gcs
```

### Testing Strategy

```python
# tests/test_storage_configuration.py

import os
import pytest
from unittest.mock import patch
from src.core.storage import StorageConfig, StorageMode, StorageConfigurationError

class TestStorageConfiguration:
    """Test storage configuration system."""
    
    def test_default_configuration(self):
        """Test defaults with no environment variables."""
        with patch.dict(os.environ, {}, clear=True):
            config = StorageConfig.from_env(load_dotenv=False)
            
            assert config.mode == StorageMode.LOCAL
            assert config.backends == frozenset(["local"])
            assert config.local_path == "./artifacts"
    
    def test_s3_configuration(self):
        """Test S3 configuration from environment."""
        with patch.dict(os.environ, {
            "ARTIFACT_STORAGE_MODE": "cloud",
            "ARTIFACT_STORAGE_BACKENDS": "s3",
            "ARTIFACT_S3_BUCKET": "test-bucket",
            "ARTIFACT_S3_PREFIX": "artifacts/",
            "ARTIFACT_S3_REGION": "us-west-2",
        }):
            config = StorageConfig.from_env(load_dotenv=False)
            
            assert config.mode == StorageMode.CLOUD
            assert config.backends == frozenset(["s3"])
            assert config.s3_config.bucket == "test-bucket"
            assert config.s3_config.prefix == "artifacts/"
            assert config.s3_config.region == "us-west-2"
    
    def test_missing_required_config(self):
        """Test error on missing required configuration."""
        with patch.dict(os.environ, {
            "ARTIFACT_STORAGE_BACKENDS": "s3",
            # Missing ARTIFACT_S3_BUCKET
        }):
            with pytest.raises(StorageConfigurationError) as exc:
                StorageConfig.from_env(load_dotenv=False)
            
            assert "ARTIFACT_S3_BUCKET is required" in str(exc.value)
    
    def test_configuration_immutability(self):
        """Test configuration cannot be modified."""
        config = StorageConfig()
        
        with pytest.raises(AttributeError):
            config.mode = StorageMode.CLOUD
        
        with pytest.raises(AttributeError):
            config.backends = frozenset(["s3"])
    
    def test_sensitive_values_masked(self):
        """Test sensitive values are not in string representation."""
        with patch.dict(os.environ, {
            "ARTIFACT_STORAGE_BACKENDS": "s3",
            "ARTIFACT_S3_BUCKET": "test-bucket",
            "ARTIFACT_S3_ACCESS_KEY_ID": "AKIAIOSFODNN7EXAMPLE",
            "ARTIFACT_S3_SECRET_ACCESS_KEY": "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
        }):
            config = StorageConfig.from_env(load_dotenv=False)
            config_str = str(config)
            
            assert "test-bucket" in config_str
            assert "AKIAIOSFODNN7EXAMPLE" not in config_str
            assert "wJalrXUtnFEMI" not in config_str
```

### Security Considerations

1. **No Credentials in Code**
   - All credentials from environment only
   - Support credential chains (IAM roles preferred)

2. **Masked Logging**
   - Sensitive values never logged
   - Config string representation is safe

3. **Validation**
   - Validate configuration early
   - Fail fast with clear errors

4. **Immutability**
   - Configuration cannot be changed after creation
   - Prevents accidental credential exposure

## Notes
- Configuration is the foundation for multi-backend support
- Must be simple for basic use cases but flexible for advanced needs
- Error messages are critical for good developer experience
- Security must be built-in from the start
- Consider future configuration needs in design