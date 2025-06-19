# TASK-20250119-07 - Implement Package-Based Plugin Discovery
Status: BACKLOG
Priority: HIGH
Assignee: Unassigned
Created: 2025-01-19
Updated: 2025-01-19

## User Story
As a system administrator
I want to install Praxis plugins as standard Python packages
So that I can use existing Python package management tools and infrastructure

## Acceptance Criteria
- Discover plugins from installed Python packages using entry points
- Support for pip, poetry, and pipenv package managers
- Plugin packages follow naming convention (praxis-plugin-*)
- Automatic discovery of all installed plugin packages
- Support for package metadata (version, dependencies, etc.)
- Integration with PyPI for public plugins
- Support for private package indexes
- Clear documentation for plugin packaging

## Testing & Validation Steps
- Unit tests for entry point discovery
- Tests with mock packages
- Integration tests with real pip-installed packages
- Tests for various package managers
- Tests for malformed packages
- Performance tests with many packages
- Private index authentication tests

## Behavioral Contract
### Inputs
- Python environment with installed packages
- Optional package name patterns to include/exclude
- Package index configuration

### Outputs
- Success: List of discovered plugin packages with metadata
- Failure: Clear errors about package issues
- Side effects: None (read-only discovery)

### Invariants
- Only packages with proper entry points are discovered
- Package discovery doesn't execute plugin code
- Failed packages don't prevent other discoveries
- Discovery results are cached for performance

## Parent/Sub Tasks
- Parent Task: TASK-20250119-02 (Secure Plugin Loader Base)
- Sub Tasks: None
- Dependencies: 
  - TASK-20250119-01 (Plugin Manifest Models)
  - TASK-20250119-02 (Secure Plugin Loader Base)

## Cross-Task Validation
- Interfaces used: PluginLoader, PluginManifest
- Integration points: PluginManager, pip/poetry
- Shared data structures: Entry point specification
- Breaking changes: None (new feature)

## Implementation Details

### 1. Define Entry Point Specification
```toml
# pyproject.toml example
[project.entry-points."praxis.plugins"]
my_transform = "my_plugin.transforms:MyTransformPlugin"
my_source = "my_plugin.sources:MySourcePlugin"
```

### 2. Create Package Plugin Loader
**File**: `src/core/plugin_package_loader.py`

```python
import pkg_resources
import importlib
import logging
from typing import List, Dict, Any, Optional
from pathlib import Path

from .plugin_loader_base import PluginLoader, PluginLoadResult
from .plugin_manifest import PluginManifest
from .plugin_manifest_parser import PluginManifestParser

logger = logging.getLogger(__name__)

class PackagePluginLoader(PluginLoader):
    """Loads plugins from installed Python packages."""
    
    ENTRY_POINT_GROUP = "praxis.plugins"
    
    async def load_plugins(self) -> List[PluginLoadResult]:
        """Discover and load plugins from installed packages."""
        results = []
        
        # Discover all entry points
        for entry_point in pkg_resources.iter_entry_points(self.ENTRY_POINT_GROUP):
            result = await self._load_entry_point(entry_point)
            results.append(result)
        
        return results
    
    async def _load_entry_point(self, entry_point) -> PluginLoadResult:
        """Load a single entry point."""
        try:
            # Get package metadata
            distribution = entry_point.dist
            metadata = {
                "package_name": distribution.project_name,
                "version": distribution.version,
                "location": distribution.location
            }
            
            # Try to load manifest from package
            manifest = await self._load_package_manifest(distribution)
            
            # Validate against pattern
            if not self._matches_pattern(entry_point.name):
                return PluginLoadResult(
                    plugin_id=entry_point.name,
                    status="skipped",
                    error=f"Plugin {entry_point.name} doesn't match pattern"
                )
            
            # Load the plugin class
            plugin_class = entry_point.load()
            
            # Validate plugin
            if not await self.validate_plugin(plugin_class, manifest):
                return PluginLoadResult(
                    plugin_id=entry_point.name,
                    status="invalid",
                    error="Plugin validation failed"
                )
            
            return PluginLoadResult(
                plugin_id=entry_point.name,
                plugin_class=plugin_class,
                manifest=manifest,
                metadata=metadata,
                source=f"package:{distribution.project_name}",
                status="success"
            )
            
        except Exception as e:
            logger.error(f"Failed to load entry point {entry_point.name}: {e}")
            return PluginLoadResult(
                plugin_id=entry_point.name,
                status="error",
                error=str(e)
            )
    
    async def _load_package_manifest(self, distribution) -> Optional[PluginManifest]:
        """Load manifest from package resources."""
        try:
            # Try to find praxis_plugin.yaml in package
            if distribution.has_metadata("praxis_plugin.yaml"):
                manifest_content = distribution.get_metadata("praxis_plugin.yaml")
                parser = PluginManifestParser()
                return parser.parse_string(manifest_content)
        except:
            pass
        
        # Generate minimal manifest from package metadata
        return None
```

### 3. Package Template for Plugin Developers
**File**: `templates/python-package/pyproject.toml`

```toml
[build-system]
requires = ["setuptools>=45", "wheel", "setuptools_scm[toml]>=6.2"]
build-backend = "setuptools.build_meta"

[project]
name = "praxis-plugin-example"
version = "0.1.0"
description = "Example Praxis plugin"
authors = [{name = "Your Name", email = "you@example.com"}]
license = {text = "Apache-2.0"}
readme = "README.md"
requires-python = ">=3.8"
keywords = ["praxis", "plugin"]
classifiers = [
    "Development Status :: 3 - Alpha",
    "Intended Audience :: Developers",
    "License :: OSI Approved :: Apache Software License",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.8",
    "Programming Language :: Python :: 3.9",
    "Programming Language :: Python :: 3.10",
    "Programming Language :: Python :: 3.11",
]

dependencies = [
    "praxis>=1.0.0",
    "pydantic>=2.0.0",
]

[project.entry-points."praxis.plugins"]
example_transform = "praxis_plugin_example.transforms:ExampleTransform"
example_source = "praxis_plugin_example.sources:ExampleSource"

[project.urls]
Homepage = "https://github.com/yourusername/praxis-plugin-example"
Documentation = "https://praxis-plugin-example.readthedocs.io"
Repository = "https://github.com/yourusername/praxis-plugin-example"
```

## Quality Gates Checklist
- [ ] All acceptance criteria met
- [ ] Code reviewed and approved
- [ ] Tests written and passing (85%+ coverage)
- [ ] Type hints complete and validated by pyright
- [ ] No linting errors (ruff/pylint)
- [ ] Documentation updated
- [ ] Example package created and tested
- [ ] PyPI integration tested
- [ ] Performance benchmarks met (< 100ms discovery time)

## Notes
- This is the preferred method for production plugin distribution
- Consider creating a Praxis plugin index/registry
- Support for namespace packages could be added later
- Integration with package managers is critical for adoption 