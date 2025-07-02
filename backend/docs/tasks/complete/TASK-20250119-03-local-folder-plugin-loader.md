# TASK-20250119-03 - Create Local Folder Plugin Loader
Status: BACKLOG
Priority: HIGH
Assignee: Unassigned
Created: 2025-01-19
Updated: 2025-01-19

## User Story
As a plugin developer
I want to load plugins from local folders during development
So that I can test my plugins without packaging or installing them

## Acceptance Criteria
- Implement LocalFolderPluginLoader extending PluginLoader base class
- Support scanning directories for plugins with praxis_plugin.yaml manifests
- Support Python module dynamic loading from folder paths
- Handle nested plugin directories (e.g., plugins/category/plugin_name/)
- Validate folder structure and required files
- Support hot-reloading for development workflow
- Clear error messages for missing or invalid plugins
- Thread-safe file operations

## Testing & Validation Steps
- Unit tests for folder discovery and validation
- Tests for dynamic module loading from paths
- Tests for manifest file discovery and parsing
- Integration tests with sample folder structures
- Tests for invalid folder structures
- Hot-reload functionality tests
- Performance tests for large folder structures
- Concurrent access safety tests

## Behavioral Contract
### Inputs
- Root plugin directory path
- Optional folder patterns to include/exclude
- Security context from parent loader

### Outputs
- Success: List of discovered and loaded plugins
- Failure: Detailed errors about folder/file issues
- Side effects: None (read-only operations)

### Invariants
- Only folders with valid manifests are considered plugins
- Plugin folders must contain __init__.py or plugin.py
- Module loading doesn't pollute global namespace
- Failed plugins don't prevent others from loading

## Parent/Sub Tasks
- Parent Task: TASK-20250119-02 (Secure Plugin Loader Base)
- Sub Tasks: None
- Dependencies: 
  - TASK-20250119-01 (Plugin Manifest Models)
  - TASK-20250119-02 (Secure Plugin Loader Base)

## Cross-Task Validation
- Interfaces used: PluginLoader, PluginManifest, PluginLoadResult
- Integration points: PluginManager will instantiate this loader
- Shared data structures: Manifest YAML format
- Breaking changes: None (new feature)

## Implementation Details

Due to the size of the implementation, detailed code is provided separately.
The implementation includes:

1. **LocalFolderPluginLoader class** (src/core/plugin_local_folder_loader.py)
   - Extends PluginLoader base class
   - Implements folder scanning and plugin discovery
   - Dynamic Python module loading
   - Pattern-based include/exclude filtering
   - Hot-reload support with module cache management

2. **Comprehensive test suite** (tests/core/test_local_folder_plugin_loader.py)
   - Tests for plugin discovery in nested folders
   - Pattern matching tests
   - Invalid manifest handling
   - Hot-reload functionality
   - Concurrent loading tests

3. **Integration with PluginManager** 
   - Updates to dependency container
   - Configuration examples

See implementation details in code comments.

## Quality Gates Checklist
- [ ] All acceptance criteria met
- [ ] Code reviewed and approved
- [ ] Tests written and passing (85%+ coverage)
- [ ] Type hints complete and validated by pyright
- [ ] No linting errors (ruff/pylint)
- [ ] Documentation updated
- [ ] Thread safety verified
- [ ] File operations are secure
- [ ] Performance benchmarks met (< 100ms for 10 plugins)
- [ ] Hot-reload functionality tested

## Notes
- This loader is primarily for development workflows
- Production deployments should use package-based plugins
- Consider adding file watching for automatic hot-reload
- Module isolation prevents plugin conflicts 