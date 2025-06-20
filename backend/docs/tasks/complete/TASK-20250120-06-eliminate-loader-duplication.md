# TASK-20250120-06 - Eliminate Code Duplication in Plugin Loaders
Status: COMPLETE
Priority: LOW
Assignee: Claude
Created: 2025-01-20
Updated: 2025-01-20
Completed: 2025-01-20

## User Story
As a developer maintaining the plugin system
I want plugin loaders to share common discovery and caching logic
So that fixes and improvements only need to be made in one place

## Current Problem Understanding

The plugin loader classes have significant code duplication:
1. **Discovery logic repeated**: Each loader reimplements directory scanning, manifest parsing
2. **Caching logic duplicated**: Same manifest caching pattern in 3+ places  
3. **Error handling inconsistent**: Similar try/except blocks with slight variations
4. **Maintenance burden**: Bug fixes must be applied to multiple locations

This violates DRY principle and makes the codebase harder to maintain.

### Key Affected Files
- `src/core/plugin_internal_loader.py` - ~150 lines of duplicated code
- `src/core/plugin_local_folder_loader.py` - Similar implementation
- `src/core/plugin_package_loader.py` - Similar patterns
- `src/core/plugin_loader_base.py` - Base class that could provide more

## Acceptance Criteria
- [ ] Common discovery logic extracted to base class or mixin
- [ ] Manifest caching centralized in one place
- [ ] Error handling standardized across all loaders
- [ ] Each loader only contains unique logic
- [ ] Code reduction of 40-60% in loader classes
- [ ] All existing functionality preserved
- [ ] Performance maintained or improved

## Gherkin Scenarios

```gherkin
Feature: DRY Plugin Loading

Scenario: Consistent plugin discovery
  Given I have plugins in different locations (internal, local, package)
  When each loader discovers plugins
  Then they all use the same core discovery logic
  And only the path resolution differs
  And error handling is consistent

Scenario: Centralized manifest caching
  Given multiple loaders loading the same plugin
  When they check for cached manifests
  Then they use a shared caching mechanism
  And cache invalidation works consistently
  And memory usage is optimized

Scenario: Easy maintenance
  Given a bug in manifest parsing logic
  When I fix it in the base implementation
  Then all loaders automatically get the fix
  And no loader-specific patches needed
```

## Implementation Summary

Extracted common functionality into reusable mixins:

1. **FilesystemDiscoveryMixin**: Handles manifest discovery and caching from filesystem
2. **AuditLoggingMixin**: Provides standardized audit logging with finalize_plugin_load wrapper
3. **ModuleLoadingMixin**: Manages module caching and name generation
4. **ManifestCachingMixin**: Centralizes manifest cache management with timestamps

Refactored all plugin loaders to use appropriate mixins:
- InternalPluginLoader: Uses FilesystemDiscovery and AuditLogging
- LocalFolderPluginLoader: Uses Filesystem, Audit, and Module mixins
- PackagePluginLoader: Uses Audit and ManifestCaching mixins

Also fixed async compatibility issue in SandboxedPluginExecutor where _create_context
and _process_parameters were not being awaited (side effect of TASK-20250120-05).

## Testing & Validation Steps

### Unit Tests Required
- Test base class/mixin functionality
- Test each loader's unique behavior
- Verify shared logic works correctly
- Test cache behavior across loaders
- Test error handling consistency

### Integration Tests Required
- Test all loaders discover plugins correctly
- Verify no functionality regression
- Test mixed plugin sources
- Performance benchmarks

### Manual Testing Checklist
- [ ] All existing plugins still load
- [ ] Plugin discovery works for all types
- [ ] Error messages are consistent
- [ ] Performance is maintained
- [ ] Cache invalidation works

### Performance Criteria
- Plugin discovery time unchanged
- Memory usage reduced (shared cache)
- No additional overhead

## Behavioral Contract

### Base Discovery Mixin
```python
class FilesystemDiscoveryMixin:
    """Shared discovery logic for filesystem-based loaders."""
    
    def _discover_plugins(self, search_paths: List[Path]) -> Dict[str, PluginManifest]:
        """Common discovery implementation."""
        discovered = {}
        for path in search_paths:
            if manifest := self._try_load_manifest(path):
                discovered[manifest.id] = manifest
        return discovered
    
    def _try_load_manifest(self, path: Path) -> Optional[PluginManifest]:
        """Load and validate manifest with caching."""
        # Shared implementation
    
    @abstractmethod
    def _get_search_paths(self) -> List[Path]:
        """Each loader provides its specific paths."""
        pass
```

### Standardized Error Handling
```python
class LoaderError(Exception):
    """Base exception for all loader errors."""
    pass

class ManifestError(LoaderError):
    """Manifest parsing/validation errors."""
    pass

class DiscoveryError(LoaderError):
    """Plugin discovery errors."""
    pass
```

## Implementation Plan

### Step 1: Create FilesystemDiscoveryMixin
```python
# src/core/plugin_discovery_mixin.py
class FilesystemDiscoveryMixin:
    def __init__(self):
        self._manifest_cache: Dict[str, PluginManifest] = {}
        self._cache_lock = threading.Lock()
    
    # Common methods here
```

### Step 2: Extract common patterns
1. Identify exact duplicated code blocks
2. Extract to mixin methods
3. Parameterize differences

### Step 3: Refactor InternalPluginLoader
1. Inherit from mixin
2. Remove duplicated methods
3. Implement only `_get_search_paths()`

### Step 4: Refactor LocalFolderPluginLoader
1. Same pattern as internal loader
2. Focus on unique local folder logic

### Step 5: Refactor PackagePluginLoader  
1. May need different approach (uses entry points)
2. Extract what can be shared
3. Keep package-specific logic

### Step 6: Standardize error handling
1. Create exception hierarchy
2. Update all loaders to use it
3. Ensure consistent error messages

### Step 7: Update tests
1. Test mixin separately
2. Update loader tests
3. Add integration tests

## Parent/Sub Tasks
- Parent Task: Code smell remediation initiative
- Related: General code quality improvements

## Cross-Task Validation
- Interfaces: Loader public API unchanged
- Integration: PluginManager continues to work
- Breaking changes: None (internal refactoring)
- Dependencies: No new dependencies

## Code References
- All `plugin_*_loader.py` files
- `plugin_loader_base.py` - Enhance base class
- Tests for each loader type

## Example Refactoring

### Before (Duplicated in each loader)
```python
class InternalPluginLoader:
    def discover_plugins(self) -> Dict[str, PluginManifest]:
        plugins = {}
        for dir_path in self._get_plugin_dirs():
            manifest_path = dir_path / "manifest.yaml"
            if manifest_path.exists():
                try:
                    with open(manifest_path) as f:
                        data = yaml.safe_load(f)
                    manifest = PluginManifest(**data)
                    plugins[manifest.id] = manifest
                except Exception as e:
                    logger.error(f"Failed to load {manifest_path}: {e}")
        return plugins

class LocalFolderPluginLoader:
    def discover_plugins(self) -> Dict[str, PluginManifest]:
        plugins = {}
        for dir_path in self._get_local_dirs():  # Only difference!
            manifest_path = dir_path / "manifest.yaml"
            if manifest_path.exists():
                try:
                    with open(manifest_path) as f:
                        data = yaml.safe_load(f)
                    manifest = PluginManifest(**data)
                    plugins[manifest.id] = manifest
                except Exception as e:
                    logger.error(f"Failed to load {manifest_path}: {e}")
        return plugins
```

### After (DRY with mixin)
```python
class InternalPluginLoader(FilesystemDiscoveryMixin):
    def _get_search_paths(self) -> List[Path]:
        return self._get_plugin_dirs()

class LocalFolderPluginLoader(FilesystemDiscoveryMixin):
    def _get_search_paths(self) -> List[Path]:
        return self._get_local_dirs()
```

## Success Metrics
- Lines of code reduced by 40-60%
- Single source of truth for discovery logic
- Easier to add new loader types
- Consistent behavior across all loaders