# Product Requirements Document: Praxis Externalized Plugin System

## 1. Executive Summary

This document outlines the requirements for implementing an externalized plugin system for Praxis. The goal is to enable loading plugins from external sources (Python packages, Git repositories) without requiring them to be part of the core Praxis codebase, making the system more modular, flexible, and maintainable.

## 2. Background and Context

### 2.1 Current Architecture

Praxis currently uses a monolithic approach to plugins, where all plugin code is bundled within the main codebase. Plugins are discovered through reflection by scanning the `backend/src/plugins` directory for classes that inherit from `PluginBase`, and are registered in a central `StepRegistry`.

This approach has several limitations:
- All plugins must be included in the core codebase
- Teams must fork or modify the codebase to add custom plugins
- The codebase grows large and becomes harder to maintain
- Deployment requires rebuilding the entire application

### 2.2 Problem Statement

We need to enable teams to develop, distribute, and use their own plugins without modifying the core Praxis codebase. This will make Praxis more versatile as an open-source project and allow different development teams to maintain their own plugin ecosystems.

## 3. Project Objectives

### 3.1 Primary Goals (Must-Have)

1. Enable loading plugins from external Python packages via standard entry points
2. Support loading plugins directly from Git repositories
3. Maintain backward compatibility with the existing plugin system
4. Provide a clean, well-documented API for plugin developers
5. Ensure security and integrity of loaded plugins

### 3.2 Secondary Goals (Want-to-Have)

1. Plugin versioning and dependency management
2. Plugin metadata and documentation discovery
3. Plugin configuration through a centralized configuration system
4. Ability to enable/disable plugins without code changes

### 3.3 Success Metrics

1. Can load and run at least 3 example plugins from external Python packages
2. Can load and run at least 3 example plugins from Git repositories
3. All existing core plugins continue to function correctly
4. Documentation and examples are complete and usable by developers

## 4. Stakeholders

| Stakeholder | Role | Interests |
|-------------|------|-----------|
| Development Teams | Plugin Developers | Need to create and maintain their own plugins |
| DevOps Teams | System Administrators | Need to deploy Praxis with specific plugins |
| End Users | Praxis Users | Need a consistent experience regardless of plugin source |
| Core Praxis Team | Framework Maintainers | Need to maintain the core system without plugins bloat |

## 5. User Stories

### 5.1 Plugin Developer

"As a plugin developer, I want to create and distribute my custom Praxis plugins as Python packages, so that other teams can easily install and use them without modifying the core Praxis codebase."

### 5.2 DevOps Engineer

"As a DevOps engineer, I want to specify which Git repositories to load plugins from in a configuration file, so that I can deploy Praxis with the exact plugins my team needs."

### 5.3 System Administrator  

"As a system administrator, I want to update plugins without redeploying the entire Praxis application, so that I can quickly apply bug fixes and improvements."

### 5.4 Praxis Core Developer

"As a Praxis core developer, I want to move non-essential plugins out of the core codebase, so that the main repository stays lean and focused."

## 6. Technical Requirements

### 6.1 Package-Based Plugin System (Phase 1)

#### 6.1.1 Plugin Package Specification (P10)

1. Define a standardized structure for Praxis plugin packages:
   - Must include a `setup.py` or `pyproject.toml` with entry points
   - Must declare dependencies and compatibility with Praxis versions
   - Must use the naming convention `praxis-plugin-*` (e.g., `praxis-plugin-aws`)

2. Define an entry point specification for plugins:
   ```python
   # In setup.py
   entry_points={
       'praxis.plugins': [
           'plugin_name = package.module:PluginClass',
       ],
   }
   ```

3. Support for plugin metadata:
   - Name, version, description, author
   - Documentation URL
   - Required Praxis version
   - Dependencies on other plugins

4. Require plugins to inherit from `PluginBase` and adhere to the plugin contract.

#### 6.1.2 Plugin Discovery and Loading (P10)

1. Extend the plugin discovery mechanism to scan for installed packages with Praxis plugin entry points.
2. Load plugins from both local directories (existing behavior) and installed packages.
3. Implement plugin validation to ensure compatibility and security.
4. Handle plugin conflicts (same name from different sources) with clear error messages.

#### 6.1.3 Plugin Configuration (P8)

1. Add a configuration system for specifying which plugins to load:
   ```yaml
   plugins:
     package_sources:
       enabled: true
       include: ["*"]  # Load all installed plugins
       exclude: ["praxis-plugin-example"]  # Exclude specific plugins
   ```

2. Support for plugin-specific configuration:
   ```yaml
   plugins:
     config:
       aws_connector:  # Plugin-specific configuration
         region: "us-west-2"
         timeout: 30
   ```

### 6.2 Git Repository Plugin Loading (Phase 2)

#### 6.2.1 Git Repository Specification (P9)

1. Define a format for specifying Git repositories containing plugins:
   ```yaml
   plugins:
     git_sources:
       - url: "https://github.com/org/praxis-plugins.git"
         branch: "main"
         plugins_dir: "plugins"  # Directory within repo containing plugins
         auth:
           type: "ssh_key"
           key_path: "/path/to/key"  # Optional
       - url: "https://github.com/org/another-plugin-repo.git"
         branch: "stable"
         depth: 1  # Shallow clone
   ```

2. Support for authentication:
   - SSH keys
   - HTTPS with username/password (via environment variables)
   - Personal access tokens

3. Define a structure for plugin repositories:
   - Must have a clear directory structure (e.g., `plugins/category/plugin_name/`)
   - Must include a manifest file (`praxis_plugin.yaml`) with metadata

#### 6.2.2 Git Plugin Loading (P9)

1. Implement a secure mechanism for cloning and updating Git repositories.
2. Maintain a local cache of cloned repositories to avoid repeated cloning.
3. Implement periodic updates with configurable frequency.
4. Handle Git errors gracefully with clear error messages.

#### 6.2.3 Security Measures (P8)

1. Implement repository validation before loading plugins.
2. Add support for plugin signature verification.
3. Provide sandbox options for limiting plugin capabilities.
4. Log all plugin loading events for audit purposes.

## 7. Implementation Details

### 7.1 Directory Structure

```
backend/
├── src/
│   ├── core/
│   │   ├── plugin_discovery.py        # Modified to discover from multiple sources
│   │   ├── plugin_manager.py          # New file for centralized plugin management
│   │   ├── plugin_package_loader.py   # New file for loading from packages
│   │   ├── plugin_git_loader.py       # New file for loading from Git repos
│   │   ├── plugin_validator.py        # New file for plugin validation
│   │   ├── plugin_config.py           # New file for plugin configuration
│   │   ├── dependency_container.py    # Modified to use plugin_manager
│   │   └── step_registry.py           # Modified to work with external plugins
│   └── utils/
│       ├── git_utils.py               # New file for Git operations
│       └── security_utils.py          # New file for security functions
├── tests/
│   ├── core/
│   │   ├── test_plugin_discovery.py   # Updated tests
│   │   ├── test_plugin_manager.py     # New tests
│   │   ├── test_plugin_package_loader.py  # New tests
│   │   └── test_plugin_git_loader.py  # New tests
│   └── fixtures/
│       └── example_plugins/           # Test plugins for unit tests
└── docs/
    ├── externalized_plugin_system.md  # This PRD
    └── plugin_development_guide.md    # New guide for plugin developers
```

### 7.2 Files to Modify

#### 7.2.1 Backend Files

| File | Changes Required |
|------|-----------------|
| `backend/src/core/plugin_discovery.py` | 1. Modify `discover_plugins()` to use `PluginManager` instead of direct discovery.<br>2. Add support for discovering plugins from multiple sources.<br>3. Move directory scanning logic to a separate method that can be reused. |
| `backend/src/core/step_registry.py` | 1. Update to handle plugins with same name from different sources.<br>2. Add source information to registered plugins.<br>3. Add methods for plugin reload and hot-swapping. |
| `backend/src/core/dependency_container.py` | 1. Add `get_plugin_manager()` method.<br>2. Initialize `PluginManager` with configuration.<br>3. Update `get_step_registry()` to use `PluginManager`. |
| `backend/src/plugins/plugin_base.py` | 1. Add metadata support (version, author, etc.).<br>2. Add validation methods for plugin interface compliance.<br>3. Ensure compatibility with both local and external plugins. |
| `backend/src/config.py` | 1. Add configuration options for plugin sources.<br>2. Add settings for Git repositories, authentication, and security. |
| `backend/src/core/orchestrator.py` | 1. Update to work with dynamically loaded plugins.<br>2. Handle plugin loading errors gracefully. |

#### 7.2.2 New Files

| File | Purpose |
|------|---------|
| `backend/src/core/plugin_manager.py` | Central component that coordinates plugin discovery, loading, validation, and registration from all sources. |
| `backend/src/core/plugin_package_loader.py` | Responsible for discovering and loading plugins from installed Python packages using entry points. |
| `backend/src/core/plugin_git_loader.py` | Handles cloning, updating, and loading plugins from Git repositories. |
| `backend/src/core/plugin_validator.py` | Validates plugins for compatibility, security, and interface compliance. |
| `backend/src/core/plugin_config.py` | Manages plugin-specific configuration and settings. |
| `backend/src/utils/git_utils.py` | Utilities for Git operations (clone, pull, checkout, etc.). |
| `backend/src/utils/security_utils.py` | Security functions for plugin validation, signature verification, etc. |

### 7.3 Detailed Implementation Plan

#### 7.3.1 Phase 1: Package-Based Foundation

1. **Create Plugin Manager**:
   ```python
   # backend/src/core/plugin_manager.py
   
   class PluginManager:
       def __init__(self, config=None):
           self.config = config or {}
           self.loaders = []
           self.registry = None
           
       def initialize(self, registry):
           self.registry = registry
           
           # Initialize loaders based on configuration
           if self.config.get("package_sources", {}).get("enabled", True):
               from .plugin_package_loader import PackagePluginLoader
               self.loaders.append(PackagePluginLoader(self.config))
               
           # Always add local directory loader for backward compatibility
           from .plugin_directory_loader import DirectoryPluginLoader
           self.loaders.append(DirectoryPluginLoader(self.config))
           
       def discover_and_register_plugins(self):
           """Discover and register plugins from all configured sources."""
           for loader in self.loaders:
               for plugin_id, plugin_class in loader.discover_plugins():
                   self.registry.register_plugin(plugin_id, plugin_class, source=loader.name)
                   
       def get_plugin_info(self):
           """Get information about all registered plugins."""
           return self.registry.get_plugin_info()
   ```

2. **Create Package Plugin Loader**:
   ```python
   # backend/src/core/plugin_package_loader.py
   
   import pkg_resources
   import logging
   
   logger = logging.getLogger(__name__)
   
   class PackagePluginLoader:
       name = "package"
       
       def __init__(self, config=None):
           self.config = config or {}
           self.include = self.config.get("package_sources", {}).get("include", ["*"])
           self.exclude = self.config.get("package_sources", {}).get("exclude", [])
           
       def discover_plugins(self):
           """Discover plugins from installed packages via entry points."""
           logger.info("Discovering plugins from installed packages...")
           
           for entry_point in pkg_resources.iter_entry_points('praxis.plugins'):
               try:
                   # Check if plugin should be included/excluded
                   if not self._should_load_plugin(entry_point.name):
                       logger.info(f"Skipping plugin {entry_point.name} (excluded by configuration)")
                       continue
                       
                   # Load the plugin class
                   plugin_class = entry_point.load()
                   logger.info(f"Discovered plugin {entry_point.name} from package {entry_point.dist.project_name}")
                   
                   # Validate plugin
                   from .plugin_validator import validate_plugin
                   if not validate_plugin(plugin_class):
                       logger.warning(f"Plugin {entry_point.name} failed validation, skipping")
                       continue
                       
                   yield entry_point.name, plugin_class
                   
               except Exception as e:
                   logger.error(f"Error loading plugin {entry_point.name}: {str(e)}")
                   
       def _should_load_plugin(self, plugin_name):
           """Check if plugin should be loaded based on include/exclude patterns."""
           # Implementation of include/exclude pattern matching
           # ...
   ```

3. **Update Plugin Discovery**:
   ```python
   # backend/src/core/plugin_discovery.py (modified)
   
   def discover_plugins(config=None):
       """Discover plugins from all sources.
       
       This is a backward-compatibility wrapper around PluginManager.
       """
       from .plugin_manager import PluginManager
       from .step_registry import StepRegistry
       
       registry = StepRegistry()
       manager = PluginManager(config)
       manager.initialize(registry)
       manager.discover_and_register_plugins()
       
       return registry
   ```

4. **Update Dependency Container**:
   ```python
   # backend/src/core/dependency_container.py (modified)
   
   def get_plugin_manager(self):
       """Get or create the plugin manager."""
       if "plugin_manager" not in self._instances:
           from .plugin_manager import PluginManager
           self._instances["plugin_manager"] = PluginManager(self._config.get("plugins", {}))
           
       return self._instances["plugin_manager"]
       
   def get_step_registry(self):
       """Get or create the step registry with plugins from all sources."""
       if "step_registry" not in self._instances:
           from .step_registry import StepRegistry
           registry = StepRegistry()
           
           # Initialize plugin manager with registry
           plugin_manager = self.get_plugin_manager()
           plugin_manager.initialize(registry)
           plugin_manager.discover_and_register_plugins()
           
           self._instances["step_registry"] = registry
           
       return self._instances["step_registry"]
   ```

#### 7.3.2 Phase 2: Git Integration

1. **Create Git Plugin Loader**:
   ```python
   # backend/src/core/plugin_git_loader.py
   
   import os
   import logging
   import importlib.util
   import sys
   import yaml
   from pathlib import Path
   
   from ..utils.git_utils import clone_repository, update_repository
   
   logger = logging.getLogger(__name__)
   
   class GitPluginLoader:
       name = "git"
       
       def __init__(self, config=None):
           self.config = config or {}
           self.git_sources = self.config.get("git_sources", [])
           self.cache_dir = Path(self.config.get("git_cache_dir", ".git_plugins"))
           self.cache_dir.mkdir(exist_ok=True, parents=True)
           
       def discover_plugins(self):
           """Discover plugins from configured Git repositories."""
           logger.info(f"Discovering plugins from {len(self.git_sources)} Git repositories...")
           
           for repo_config in self.git_sources:
               repo_url = repo_config.get("url")
               if not repo_url:
                   logger.warning("Skipping Git source with no URL")
                   continue
                   
               try:
                   # Clone or update repository
                   repo_path = self._prepare_repository(repo_config)
                   
                   # Find plugins in repository
                   plugins_dir = repo_config.get("plugins_dir", "plugins")
                   plugins_path = repo_path / plugins_dir
                   
                   if not plugins_path.exists() or not plugins_path.is_dir():
                       logger.warning(f"Plugins directory {plugins_path} does not exist in repository {repo_url}")
                       continue
                       
                   # Import and yield plugins
                   for plugin_id, plugin_class in self._import_plugins_from_directory(plugins_path):
                       yield plugin_id, plugin_class
                       
               except Exception as e:
                   logger.error(f"Error loading plugins from Git repository {repo_url}: {str(e)}")
                   
       def _prepare_repository(self, repo_config):
           """Clone or update the Git repository."""
           # Implementation of cloning/updating repository
           # ...
           
       def _import_plugins_from_directory(self, plugins_path):
           """Import plugins from the specified directory."""
           # Implementation of dynamic module import
           # ...
   ```

2. **Create Git Utilities**:
   ```python
   # backend/src/utils/git_utils.py
   
   import os
   import subprocess
   import logging
   import tempfile
   from pathlib import Path
   import hashlib
   
   logger = logging.getLogger(__name__)
   
   def clone_repository(url, target_dir, branch='main', depth=None, auth=None):
       """Clone a Git repository to the target directory."""
       # Implementation of git clone with proper authentication
       # ...
           
   def update_repository(repo_dir, branch='main', auth=None):
       """Update an existing Git repository."""
       # Implementation of git pull
       # ...
           
   def get_repository_hash(url, branch='main'):
       """Generate a unique hash for a repository URL and branch."""
       # Generate a unique hash for the repo URL + branch
       # ...
   ```

3. **Update Plugin Manager**:
   ```python
   # backend/src/core/plugin_manager.py (modified)
   
   def initialize(self, registry):
       self.registry = registry
       
       # Initialize loaders based on configuration
       if self.config.get("package_sources", {}).get("enabled", True):
           from .plugin_package_loader import PackagePluginLoader
           self.loaders.append(PackagePluginLoader(self.config))
           
       # Add Git loader if Git sources are configured
       if self.config.get("git_sources"):
           from .plugin_git_loader import GitPluginLoader
           self.loaders.append(GitPluginLoader(self.config))
           
       # Always add local directory loader for backward compatibility
       from .plugin_directory_loader import DirectoryPluginLoader
       self.loaders.append(DirectoryPluginLoader(self.config))
   ```

### 7.4 Configuration Example

```yaml
# config.yaml
plugins:
  # Package plugin settings
  package_sources:
    enabled: true
    include: ["*"]  # Load all installed plugins
    exclude: ["praxis-plugin-example"]  # Exclude specific plugins
  
  # Git repository sources
  git_sources:
    - url: "https://github.com/org/praxis-plugins.git"
      branch: "main"
      plugins_dir: "plugins"
      auth:
        type: "ssh_key"
        key_path: "/path/to/key"  # Optional
    - url: "https://github.com/org/another-plugin-repo.git"
      branch: "stable"
      depth: 1  # Shallow clone
  
  # Git cache settings
  git_cache_dir: ".git_plugins"
  git_update_interval: 3600  # Seconds between updates
  
  # Security settings
  security:
    verify_signatures: false  # For development only
    sandbox_plugins: false    # For development only
  
  # Plugin-specific configuration
  config:
    aws_connector:  # Plugin-specific configuration
      region: "us-west-2"
      timeout: 30
```

## 8. Testing Requirements

### 8.1 Unit Tests

1. Test plugin discovery from package entry points
2. Test plugin loading from Git repositories
3. Test plugin validation and security checks
4. Test configuration parsing and validation
5. Test plugin hot-reloading
6. Test error handling for invalid plugins

### 8.2 Integration Tests

1. Test full workflow with example plugins from packages
2. Test full workflow with example plugins from Git
3. Test interoperability between core plugins and external plugins
4. Test error recovery when plugins fail to load

### 8.3 Manual Tests

1. Install example plugin packages and verify discovery
2. Configure Git repositories and verify plugin loading
3. Verify plugin reloading on configuration changes
4. Test backward compatibility with existing code

## 9. Documentation Requirements

### 9.1 Developer Documentation

1. Plugin development guide
   - Package structure and entry points
   - Git repository structure
   - Plugin interface requirements
   - Best practices and examples

2. Plugin deployment guide
   - How to package and distribute plugins
   - How to set up Git repositories for plugins
   - Configuration options and examples

### 9.2 User Documentation

1. Plugin installation guide
   - How to install plugin packages
   - How to configure Git repositories
   - Troubleshooting common issues

2. Plugin configuration reference
   - All available configuration options
   - Examples for common use cases

## 10. Acceptance Criteria

1. All existing core plugins continue to function correctly
2. Can install and run example plugins from external packages
3. Can load and run example plugins from Git repositories
4. Configuration changes take effect without requiring restart
5. Error handling provides clear messages for troubleshooting
6. Documentation is complete and easy to follow
7. All tests pass

## 11. Milestones and Timeline

| Milestone | Description | Target Completion |
|-----------|-------------|-------------------|
| M1: Design | Complete detailed design and architecture | Week 1 |
| M2: Package Loading | Implement package-based plugin loading | Week 2 |
| M3: Git Integration | Implement Git repository plugin loading | Week 3 |
| M4: Testing | Complete testing and bug fixes | Week 4 |
| M5: Documentation | Complete documentation and examples | Week 5 |
| M6: Release | Final release and deployment | Week 6 |

## 12. Future Work (Phase 3)

1. Remote Plugin Protocol
   - Define a protocol for remote plugin execution
   - Implement proxy plugin classes for remote services
   - Add service discovery for remote plugin servers

2. Plugin Registry Service
   - Create a central registry for plugin discovery
   - Implement a client for downloading plugins from the registry
   - Add versioning and dependency management

## 13. References

1. [Praxis Plugins Documentation](http://praxis-framework.io/reference/plugins/)
2. [Python Entry Points](https://packaging.python.org/en/latest/specifications/entry-points/)
3. [Plugin Patterns in Python](https://blog.startifact.com/posts/older/plugin-framework-design.html)
4. [GitPython Documentation](https://gitpython.readthedocs.io/)
5. [Praxis Architecture Documentation](/docs/praxis-architecture-overview.md)

## 14. Glossary

| Term | Definition |
|------|------------|
| Plugin | A modular component that extends the functionality of Praxis |
| Entry Point | A mechanism in Python packaging for discovering plugins |
| StepRegistry | The component in Praxis that maps plugin names to classes |
| PluginBase | The base class that all Praxis plugins must inherit from |
| DAG | Directed Acyclic Graph, the execution model for Praxis pipelines |

## 15. Appendices

### 15.1 Example Plugin Package

```
praxis-plugin-aws/
├── README.md
├── pyproject.toml
├── src/
│   └── praxis_plugin_aws/
│       ├── __init__.py
│       ├── s3_connector.py
│       └── lambda_executor.py
└── tests/
    └── test_aws_plugins.py
```

### 15.2 Example Plugin Git Repository

```
praxis-plugins/
├── README.md
├── plugins/
│   ├── source/
│   │   └── github_connector/
│   │       ├── __init__.py
│   │       ├── plugin.py
│   │       └── models.py
│   └── transform/
│       └── markdown_processor/
│           ├── __init__.py
│           ├── plugin.py
│           └── models.py
└── examples/
    └── pipelines/
        └── github_to_markdown.yaml
```

### 15.3 Example Entry Point Definition

```toml
# pyproject.toml
[project]
name = "praxis-plugin-aws"
version = "0.1.0"
description = "AWS plugins for Praxis"
authors = [
    {name = "Your Name", email = "your.email@example.com"}
]

[project.entry-points."praxis.plugins"]
s3_connector = "praxis_plugin_aws.s3_connector:S3ConnectorPlugin"
lambda_executor = "praxis_plugin_aws.lambda_executor:LambdaExecutorPlugin"
```

---

This document provides a comprehensive guide for implementing an externalized plugin system for Praxis. By following these requirements, a junior developer should be able to implement both Phase 1 (Package-Based Foundation) and Phase 2 (Git Integration) successfully, while maintaining compatibility with the existing system.
