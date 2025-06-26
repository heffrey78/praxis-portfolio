# TASK-20250623-09 - Fix Test Dependencies and Collection Errors
Status: BACKLOG
Priority: CRITICAL BLOCKER
Assignee: TBD
Created: 2025-06-23
Updated: 2025-06-23

## User Story
As a developer
I want the test suite to run without import errors
So that I can verify my code changes and maintain quality

## Problem Statement
**Current Situation**: The test suite fails at collection with 11 import errors:
- questionary, anthropic, slack_sdk, RestrictedPython, and others
- Tests cannot run at all, blocking all development
- CI is red, preventing merges
- No way to validate suspend/resume implementation

**Desired Outcome**: Tests run successfully with proper optional dependency handling.

**Impact of Not Solving**:
- **BLOCKS ALL OTHER WORK** - Cannot verify any fixes
- No confidence in code changes
- Cannot ship to production
- Team velocity drops to zero

## User Context
**Primary User Persona**:
- Role: Any developer on the project
- Technical Level: All levels
- Use Frequency: Every code change
- Key Pain Points: Cannot run tests, cannot merge PRs

**Secondary Users**:
- CI/CD systems that need green builds
- QA engineers running test suites
- Release managers checking build status

## Business Requirements
**Strategic Alignment**: Testing is fundamental to software quality

**Success Metrics**:
- Quantitative: 100% of tests collectible
- Quantitative: Zero import errors
- Quantitative: CI build goes green
- Qualitative: Developers can run tests locally

**ROI Justification**:
- Unblocks entire team
- Enables feature delivery
- Prevents production bugs

## Functional Requirements
**Core Functionality**:
1. Fix import errors in test collection
2. Add optional dependency guards
3. Update test configuration
4. Document test setup requirements
5. Ensure CI/CD compatibility

**Developer Journey**:
- Entry Point: Run pytest
- Key Actions: Tests collect and run
- Exit Point: See test results

## Technical Context
**Integration Points**:
- pytest collection mechanism
- Python import system
- Optional dependencies
- CI/CD environment

**Data Requirements**:
- List of all failing imports
- Dependency usage analysis
- Test environment setup

**Performance Expectations**:
- Test collection <5 seconds
- No performance regression

**Security Requirements**:
- Don't expose API keys in tests
- Secure test data handling

## Constraints & Dependencies
**Technical Constraints**:
- Must work with current pytest version
- Cannot require all optional deps
- Must work in CI environment

**Timeline**: IMMEDIATE - Blocks all other work

**Dependencies**:
- None - this unblocks everything else

**Resource Constraints**: 2-4 hours to fix

## Current Import Errors

From the expert review:
```
pytest currently fails at collection (11 import errors: 
- questionary
- anthropic
- slack_sdk
- RestrictedPython
- [and others...]
```

## Required Implementation

### Step 1: Identify All Import Errors

Run pytest and collect all import errors:
```bash
cd backend
pdm run pytest --collect-only 2>&1 | grep -E "(ImportError|ModuleNotFoundError)"
```

Document each failing import and its location.

### Step 2: Implement Import Guards

Create import guard utilities:

```python
# src/utils/optional_imports.py

import importlib.util
import sys
from typing import Any, Optional
from unittest.mock import MagicMock

def import_optional(module_name: str, mock_on_missing: bool = True) -> Optional[Any]:
    """Import optional module with fallback to mock if missing."""
    if importlib.util.find_spec(module_name) is not None:
        return importlib.import_module(module_name)
    
    if mock_on_missing:
        # Create mock module
        mock = MagicMock()
        mock.__name__ = module_name
        sys.modules[module_name] = mock
        return mock
    
    return None

# Usage example:
questionary = import_optional("questionary")
anthropic = import_optional("anthropic")
```

### Step 3: Update Test Files

Fix imports in test files:

```python
# Before - Direct import
import questionary
from anthropic import Client

# After - Guarded import
from src.utils.optional_imports import import_optional

questionary = import_optional("questionary")
anthropic = import_optional("anthropic")

# Or use pytest skipif
import pytest
try:
    import questionary
    HAS_QUESTIONARY = True
except ImportError:
    HAS_QUESTIONARY = False

@pytest.mark.skipif(not HAS_QUESTIONARY, reason="questionary not installed")
def test_interactive_feature():
    pass
```

### Step 4: Update pyproject.toml

Define optional dependency groups:

```toml
[tool.pdm.dev-dependencies]
test-core = [
    "pytest>=7.0",
    "pytest-asyncio>=0.21",
    "pytest-cov>=4.0",
    "pytest-mock>=3.0",
]

[project.optional-dependencies]
interactive = ["questionary>=1.10"]
ai = ["anthropic>=0.3", "openai>=0.27"]
notifications = ["slack-sdk>=3.0"]
sandbox = ["RestrictedPython>=6.0"]
all = ["praxis[interactive,ai,notifications,sandbox]"]

[tool.pytest.ini_options]
markers = [
    "requires_anthropic: requires anthropic package",
    "requires_questionary: requires questionary package",
    "requires_slack: requires slack-sdk package",
]
```

### Step 5: Create Test Configuration

Add pytest configuration:

```python
# tests/conftest.py

import pytest
import sys
from unittest.mock import MagicMock

# Mock optional dependencies for test collection
OPTIONAL_MODULES = [
    "questionary",
    "anthropic", 
    "slack_sdk",
    "RestrictedPython",
    "openai",
    # Add all other optional modules
]

for module_name in OPTIONAL_MODULES:
    if module_name not in sys.modules:
        sys.modules[module_name] = MagicMock()

# Fixture to check optional dependencies
@pytest.fixture
def check_optional_import():
    def _check(module_name: str):
        try:
            # Try real import
            __import__(module_name)
            return True
        except ImportError:
            return False
    return _check

# Auto-skip tests that need optional deps
def pytest_collection_modifyitems(config, items):
    for item in items:
        # Check markers
        if item.get_closest_marker("requires_anthropic"):
            try:
                import anthropic
            except ImportError:
                item.add_marker(pytest.mark.skip("anthropic not installed"))
```

### Step 6: Fix Individual Test Files

Example fixes for common patterns:

```python
# tests/plugins/test_anthropic_plugin.py

import pytest

# Don't import at module level
# from anthropic import Client  # BAD

@pytest.mark.requires_anthropic
class TestAnthropicPlugin:
    def test_plugin_init(self):
        # Import inside test
        anthropic = pytest.importorskip("anthropic")
        client = anthropic.Client(api_key="test")
        # ... rest of test

# Alternative approach with fixture
@pytest.fixture
def anthropic_client():
    anthropic = pytest.importorskip("anthropic")
    return anthropic.Client(api_key="test-key")
```

### Step 7: Update CI Configuration

Ensure CI installs necessary dependencies:

```yaml
# .github/workflows/test.yml

- name: Install dependencies
  run: |
    pdm install -d
    # Install optional deps for CI
    pdm install -G test-core -G all

# Or for minimal CI:
- name: Install core dependencies only
  run: |
    pdm install -d
    pdm install -G test-core
    
- name: Run core tests only
  run: |
    pdm run pytest -m "not requires_anthropic and not requires_slack"
```

## Testing & Validation Steps

### Verification Checklist
- [ ] Run `pdm run pytest --collect-only` - no import errors
- [ ] Run `pdm run pytest` - tests execute
- [ ] Run without optional deps - appropriate tests skipped
- [ ] Run with all deps - all tests run
- [ ] CI build goes green

### Test Organization
- [ ] Optional dependency tests marked appropriately
- [ ] Core tests run without optional deps
- [ ] Clear skip messages for missing deps
- [ ] No test pollution between runs

### Documentation Updates
- [ ] Update README with test setup instructions
- [ ] Document optional dependencies
- [ ] Add troubleshooting section
- [ ] Update contributor guide

## Behavioral Contract
- Tests MUST collect without import errors
- Optional dependencies MUST be truly optional
- Core functionality MUST test without optional deps
- Skip messages MUST be informative
- CI MUST run successfully
- Local development MUST be simple

## Parent/Sub Tasks
- Parent Task: None - this blocks everything
- Blocks: ALL other tasks
- Related: Test infrastructure improvements

## Cross-Task Validation
- Enables all other testing tasks
- Must work with existing test structure
- Should support future optional deps
- Must not break existing tests

## Implementation Details

### Files to Modify
```
pyproject.toml (UPDATE - optional dependencies)
tests/conftest.py (UPDATE - import guards)
src/utils/optional_imports.py (NEW - import utilities)
.github/workflows/test.yml (UPDATE - CI config)

All test files with optional imports:
- Update to use guarded imports
- Add appropriate markers
- Fix module-level imports
```

### Quick Fix Script

For immediate relief:
```bash
#!/bin/bash
# quick_fix_imports.sh

# Find all test files with problematic imports
grep -r "import questionary\|from anthropic\|import slack_sdk\|import RestrictedPython" tests/

# Add mock modules to conftest.py
cat >> tests/conftest.py << 'EOF'

# Temporary: Mock optional dependencies
import sys
from unittest.mock import MagicMock

for module in ["questionary", "anthropic", "slack_sdk", "RestrictedPython"]:
    if module not in sys.modules:
        sys.modules[module] = MagicMock()
EOF

# Run tests
pdm run pytest
```

## Risk Assessment
**Technical Risks**:
- Mocking might hide real issues
- Tests might pass but code fails
- CI vs local environment differences

**Mitigation**:
- Clear marking of mocked tests
- Separate CI job with full deps
- Regular full integration testing

## Notes
- This is THE most critical blocker
- Quick fix first, then proper solution
- Consider vendoring critical deps
- Document dependency decisions
- Monitor for new import issues

## Definition of Done
- [ ] Zero import errors during test collection
- [ ] All tests can be collected
- [ ] CI build is green
- [ ] Core tests run without optional deps
- [ ] Documentation updated
- [ ] Team unblocked