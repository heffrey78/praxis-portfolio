# TASK-20250119-09 - Implement Plugin Registry and Cache System
Status: BACKLOG
Priority: MEDIUM
Assignee: Unassigned
Created: 2025-01-19
Updated: 2025-01-19

## User Story
As a system administrator
I want a central registry for discovering and caching plugins
So that plugin discovery is fast and I can manage plugins centrally

## Acceptance Criteria
- Central plugin registry with search capabilities
- Local cache for plugin metadata and artifacts
- Registry synchronization with remote sources
- Plugin version management
- Dependency graph visualization
- Cache invalidation strategies
- Offline mode support
- Plugin update notifications

## Testing & Validation Steps
- Unit tests for registry operations
- Cache performance tests
- Synchronization tests with mock registry
- Version conflict resolution tests
- Offline mode functionality tests
- Cache corruption recovery tests
- Concurrent access tests

## Behavioral Contract
### Inputs
- Registry URL/configuration
- Search queries and filters
- Cache settings
- Authentication credentials

### Outputs
- Success: Plugin search results, cached artifacts
- Failure: RegistryError with connectivity details
- Side effects: Cache updates, network requests

### Invariants
- Cache always reflects last successful sync
- Offline mode provides degraded but functional service
- Version constraints are always respected
- Registry operations are atomic

## Parent/Sub Tasks
- Parent Task: TASK-20250119-02 (Secure Plugin Loader Base)
- Sub Tasks: None
- Dependencies: 
  - TASK-20250119-01 (Plugin Manifest Models)
  - TASK-20250119-07 (Package-Based Discovery)

## Cross-Task Validation
- Interfaces exposed: PluginRegistry, PluginCache, RegistryClient
- Integration points: PluginManager, Package indexes
- Shared data structures: Plugin metadata, version specs
- Breaking changes: None (new feature)

## Implementation Details

### 1. Create Plugin Registry Client
**File**: `src/core/plugin_registry.py`

```python
import aiohttp
import asyncio
from typing import List, Dict, Any, Optional
from pathlib import Path
import json
from datetime import datetime, timedelta
import semantic_version
import logging

from .plugin_manifest import PluginManifest
from .plugin_cache import PluginCache

logger = logging.getLogger(__name__)

class PluginMetadata:
    """Extended metadata for registry plugins."""
    
    def __init__(self, data: dict):
        self.name = data["name"]
        self.version = data["version"]
        self.description = data.get("description", "")
        self.author = data.get("author", "")
        self.download_url = data.get("download_url", "")
        self.sha256 = data.get("sha256", "")
        self.dependencies = data.get("dependencies", [])
        self.tags = data.get("tags", [])
        self.created_at = data.get("created_at", "")
        self.downloads = data.get("downloads", 0)
        self.manifest = data.get("manifest", {})

class PluginRegistry:
    """Client for plugin registry operations."""
    
    DEFAULT_REGISTRY = "https://registry.praxis.io/v1"
    
    def __init__(
        self,
        registry_url: str = DEFAULT_REGISTRY,
        cache: Optional[PluginCache] = None,
        timeout: int = 30
    ):
        self.registry_url = registry_url.rstrip('/')
        self.cache = cache or PluginCache()
        self.timeout = timeout
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def __aenter__(self):
        """Async context manager entry."""
        self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout))
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self.session:
            await self.session.close()
    
    async def search(
        self,
        query: str = "",
        tags: List[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[PluginMetadata]:
        """Search for plugins in registry."""
        
        # Check cache first
        cache_key = f"search:{query}:{tags}:{limit}:{offset}"
        cached = await self.cache.get(cache_key)
        if cached:
            return [PluginMetadata(p) for p in cached]
        
        # Build query parameters
        params = {
            "q": query,
            "limit": limit,
            "offset": offset
        }
        if tags:
            params["tags"] = ",".join(tags)
        
        try:
            async with self.session.get(
                f"{self.registry_url}/plugins/search",
                params=params
            ) as response:
                response.raise_for_status()
                data = await response.json()
                
                # Cache results
                await self.cache.set(cache_key, data["plugins"], ttl=300)  # 5 min cache
                
                return [PluginMetadata(p) for p in data["plugins"]]
                
        except Exception as e:
            logger.error(f"Registry search failed: {e}")
            # Try cache fallback
            return await self._search_offline(query, tags)
    
    async def get_plugin(
        self,
        name: str,
        version: Optional[str] = None
    ) -> Optional[PluginMetadata]:
        """Get specific plugin metadata."""
        
        cache_key = f"plugin:{name}:{version or 'latest'}"
        cached = await self.cache.get(cache_key)
        if cached:
            return PluginMetadata(cached)
        
        try:
            url = f"{self.registry_url}/plugins/{name}"
            if version:
                url += f"/versions/{version}"
            
            async with self.session.get(url) as response:
                response.raise_for_status()
                data = await response.json()
                
                # Cache plugin data
                await self.cache.set(cache_key, data, ttl=3600)  # 1 hour cache
                
                return PluginMetadata(data)
                
        except Exception as e:
            logger.error(f"Failed to get plugin {name}: {e}")
            return None
    
    async def download_plugin(
        self,
        plugin: PluginMetadata,
        target_dir: Path
    ) -> Path:
        """Download plugin package."""
        
        # Check cache first
        cached_path = await self.cache.get_artifact(plugin.name, plugin.version)
        if cached_path and cached_path.exists():
            logger.info(f"Using cached plugin {plugin.name}:{plugin.version}")
            return cached_path
        
        try:
            async with self.session.get(plugin.download_url) as response:
                response.raise_for_status()
                content = await response.read()
                
                # Verify checksum
                if plugin.sha256:
                    import hashlib
                    if hashlib.sha256(content).hexdigest() != plugin.sha256:
                        raise ValueError("Checksum verification failed")
                
                # Save to cache
                cached_path = await self.cache.store_artifact(
                    plugin.name,
                    plugin.version,
                    content
                )
                
                return cached_path
                
        except Exception as e:
            logger.error(f"Failed to download plugin {plugin.name}: {e}")
            raise
    
    async def check_updates(
        self,
        installed_plugins: Dict[str, str]
    ) -> Dict[str, str]:
        """Check for plugin updates."""
        updates = {}
        
        for name, current_version in installed_plugins.items():
            try:
                latest = await self.get_plugin(name)
                if latest and semantic_version.Version(latest.version) > semantic_version.Version(current_version):
                    updates[name] = latest.version
            except Exception as e:
                logger.warning(f"Failed to check updates for {name}: {e}")
        
        return updates
    
    async def _search_offline(
        self,
        query: str,
        tags: List[str]
    ) -> List[PluginMetadata]:
        """Search in local cache when offline."""
        # Implementation for offline search
        return []
```

### 2. Create Plugin Cache System
**File**: `src/core/plugin_cache.py`

```python
import json
import asyncio
from pathlib import Path
from typing import Any, Optional, Dict
import aiofiles
import shutil
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

class PluginCache:
    """Local cache for plugin metadata and artifacts."""
    
    def __init__(self, cache_dir: Path = None):
        self.cache_dir = cache_dir or Path.home() / ".praxis" / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.metadata_dir = self.cache_dir / "metadata"
        self.artifacts_dir = self.cache_dir / "artifacts"
        self.metadata_dir.mkdir(exist_ok=True)
        self.artifacts_dir.mkdir(exist_ok=True)
        self._lock = asyncio.Lock()
    
    async def get(self, key: str) -> Optional[Any]:
        """Get cached data by key."""
        async with self._lock:
            cache_file = self.metadata_dir / f"{key.replace(':', '_')}.json"
            
            if not cache_file.exists():
                return None
            
            try:
                async with aiofiles.open(cache_file, 'r') as f:
                    data = json.loads(await f.read())
                
                # Check expiry
                if data.get("expires_at"):
                    expires = datetime.fromisoformat(data["expires_at"])
                    if datetime.utcnow() > expires:
                        cache_file.unlink()
                        return None
                
                return data["value"]
                
            except Exception as e:
                logger.error(f"Cache read error: {e}")
                return None
    
    async def set(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None
    ):
        """Set cached data with optional TTL in seconds."""
        async with self._lock:
            cache_file = self.metadata_dir / f"{key.replace(':', '_')}.json"
            
            data = {
                "key": key,
                "value": value,
                "created_at": datetime.utcnow().isoformat()
            }
            
            if ttl:
                data["expires_at"] = (
                    datetime.utcnow() + timedelta(seconds=ttl)
                ).isoformat()
            
            try:
                async with aiofiles.open(cache_file, 'w') as f:
                    await f.write(json.dumps(data))
            except Exception as e:
                logger.error(f"Cache write error: {e}")
    
    async def get_artifact(
        self,
        plugin_name: str,
        version: str
    ) -> Optional[Path]:
        """Get cached plugin artifact path."""
        artifact_dir = self.artifacts_dir / plugin_name / version
        if artifact_dir.exists():
            # Find package file
            for ext in ['.tar.gz', '.whl', '.zip']:
                pkg_file = artifact_dir / f"{plugin_name}-{version}{ext}"
                if pkg_file.exists():
                    return pkg_file
        return None
    
    async def store_artifact(
        self,
        plugin_name: str,
        version: str,
        content: bytes
    ) -> Path:
        """Store plugin artifact in cache."""
        artifact_dir = self.artifacts_dir / plugin_name / version
        artifact_dir.mkdir(parents=True, exist_ok=True)
        
        # Determine file extension from content
        ext = '.tar.gz'  # Default
        if content.startswith(b'PK'):
            ext = '.whl' if b'WHEEL' in content[:1000] else '.zip'
        
        artifact_path = artifact_dir / f"{plugin_name}-{version}{ext}"
        
        async with aiofiles.open(artifact_path, 'wb') as f:
            await f.write(content)
        
        return artifact_path
    
    async def clear(self, older_than_days: int = 30):
        """Clear old cache entries."""
        cutoff = datetime.utcnow() - timedelta(days=older_than_days)
        
        # Clear metadata
        for cache_file in self.metadata_dir.glob("*.json"):
            try:
                mtime = datetime.fromtimestamp(cache_file.stat().st_mtime)
                if mtime < cutoff:
                    cache_file.unlink()
            except:
                pass
        
        # Clear artifacts
        for plugin_dir in self.artifacts_dir.iterdir():
            if plugin_dir.is_dir():
                for version_dir in plugin_dir.iterdir():
                    try:
                        mtime = datetime.fromtimestamp(version_dir.stat().st_mtime)
                        if mtime < cutoff:
                            shutil.rmtree(version_dir)
                    except:
                        pass
    
    def get_cache_size(self) -> int:
        """Get total cache size in bytes."""
        total = 0
        for path in self.cache_dir.rglob("*"):
            if path.is_file():
                total += path.stat().st_size
        return total
```

### 3. Create Tests
**File**: `tests/core/test_plugin_registry.py`

```python
import pytest
from unittest.mock import Mock, patch
import aiohttp
from src.core.plugin_registry import PluginRegistry, PluginMetadata
from src.core.plugin_cache import PluginCache

class TestPluginRegistry:
    """Test plugin registry operations."""
    
    @pytest.mark.asyncio
    async def test_search_plugins(self):
        """Test searching for plugins."""
        mock_response = {
            "plugins": [
                {
                    "name": "test-plugin",
                    "version": "1.0.0",
                    "description": "Test plugin",
                    "author": "Test Author"
                }
            ]
        }
        
        with patch('aiohttp.ClientSession.get') as mock_get:
            mock_get.return_value.__aenter__.return_value.json = asyncio.coroutine(
                lambda: mock_response
            )
            mock_get.return_value.__aenter__.return_value.raise_for_status = Mock()
            
            async with PluginRegistry() as registry:
                results = await registry.search("test")
                
                assert len(results) == 1
                assert results[0].name == "test-plugin"
    
    @pytest.mark.asyncio
    async def test_cache_fallback(self):
        """Test cache fallback when registry is unavailable."""
        cache = PluginCache()
        
        # Pre-populate cache
        await cache.set("search:test:::50:0", [
            {"name": "cached-plugin", "version": "1.0.0"}
        ])
        
        with patch('aiohttp.ClientSession.get') as mock_get:
            mock_get.side_effect = aiohttp.ClientError("Connection failed")
            
            async with PluginRegistry(cache=cache) as registry:
                results = await registry.search("test")
                
                # Should return cached results
                assert len(results) > 0
```

## Quality Gates Checklist
- [ ] All acceptance criteria met
- [ ] Code reviewed and approved
- [ ] Tests written and passing (85%+ coverage)
- [ ] Type hints complete and validated by pyright
- [ ] No linting errors (ruff/pylint)
- [ ] Documentation updated
- [ ] Performance benchmarks met (< 50ms for cached queries)
- [ ] Network error handling tested
- [ ] Cache size management implemented

## Notes
- Consider using CDN for plugin distribution
- Registry API should be versioned
- Cache should be configurable per environment
- Future: P2P plugin sharing for offline environments
- Consider plugin signing for security 