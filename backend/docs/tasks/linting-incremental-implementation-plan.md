# Incremental Linting Implementation Plan

## Overview

This plan provides a phased approach to implementing comprehensive linting and type checking in the Praxis codebase, designed to avoid overwhelming developers with errors while systematically improving code quality.

## Current State Analysis

### Existing Tools (in pyproject.toml)
- **black**: Code formatter (configured)
- **isort**: Import sorter (configured)
- **flake8**: Linter (installed but not configured)
- **mypy**: Type checker (basic config, `disallow_untyped_defs = true`)
- **pyright**: Type checker (basic mode in pyrightconfig.json)
- **pre-commit**: Hook framework (installed but not configured)

### Key Issues to Address
1. No active linting enforcement
2. Type checking is set to basic/permissive modes
3. No pre-commit hooks to catch issues early
4. No configuration for unused imports detection
5. Inconsistent code style enforcement

## Phased Implementation Strategy

### Phase 1: Foundation (Week 1)
**Goal**: Establish baseline formatting and basic linting without breaking changes

#### 1.1 Switch to Ruff (Modern, Fast Python Linter)
```toml
# Add to pyproject.toml
[tool.ruff]
target-version = "py311"
line-length = 88
select = [
    "E",    # pycodestyle errors (subset)
    "W",    # pycodestyle warnings (subset)
    "F",    # pyflakes
    "I",    # isort
]
ignore = [
    "E501",  # line too long (handled by formatter)
]

[tool.ruff.per-file-ignores]
"__init__.py" = ["F401"]  # unused imports in __init__ files are OK
```

#### 1.2 Configure Pre-commit Hooks
Create `.pre-commit-config.yaml`:
```yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.8.3
    hooks:
      - id: ruff
        args: [--fix]
      - id: ruff-format

  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v5.0.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-added-large-files
```

#### 1.3 Initial Cleanup Script
```bash
# Fix all auto-fixable issues
pdm run ruff check src tests --fix
pdm run ruff format src tests
```

### Phase 2: Import Management (Week 2)
**Goal**: Clean up imports and enforce import ordering

#### 2.1 Enable Unused Import Detection
```toml
# Update ruff config
[tool.ruff]
select = [
    # ... previous selections
    "F401",  # unused imports
    "I001",  # unsorted imports
]
```

#### 2.2 Auto-fix Import Issues
```bash
# Remove unused imports automatically
pdm run ruff check src tests --fix --select F401
```

### Phase 3: Type Checking - Level 1 (Week 3-4)
**Goal**: Basic type checking without full strictness

#### 3.1 Update Pyright Configuration
```json
{
    "include": ["src"],
    "exclude": ["**/node_modules", "**/__pycache__"],
    "typeCheckingMode": "standard",
    "reportMissingImports": "warning",
    "reportMissingTypeStubs": false,
    "reportUnknownParameterType": "warning",
    "reportUnknownReturnType": "warning",
    "reportUnknownVariableType": "warning",
    "reportUnknownMemberType": false
}
```

#### 3.2 Add Type Checking to Ruff
```toml
[tool.ruff]
select = [
    # ... previous selections
    "UP",    # pyupgrade
    "B",     # flake8-bugbear
    "SIM",   # flake8-simplify
    "TCH",   # flake8-type-checking
]
```

### Phase 4: Code Quality Rules (Week 5-6)
**Goal**: Enforce better coding practices

#### 4.1 Enable More Ruff Rules
```toml
[tool.ruff]
select = [
    # ... previous selections
    "ARG",   # flake8-unused-arguments
    "PTH",   # flake8-use-pathlib
    "RET",   # flake8-return
    "TRY",   # tryceratops
    "RUF",   # Ruff-specific rules
]
ignore = [
    # ... previous ignores
    "TRY003",  # Avoid specifying long messages outside exception class
]
```

### Phase 5: Type Checking - Level 2 (Week 7-8)
**Goal**: Stricter type checking

#### 5.1 Upgrade Pyright to Strict Mode
```json
{
    "typeCheckingMode": "strict",
    "reportMissingImports": "error",
    "reportUnknownParameterType": "error",
    "reportUnknownReturnType": "error",
    "reportUnknownVariableType": "error",
    "reportUnknownMemberType": "warning",
    "reportAny": false  // Too strict for now
}
```

#### 5.2 Update Mypy Configuration
```toml
[tool.mypy]
python_version = "3.11"
strict = true
warn_return_any = true
warn_unused_configs = true
disallow_untyped_calls = true
disallow_untyped_defs = true
disallow_incomplete_defs = true
check_untyped_defs = true
disallow_untyped_decorators = true
no_implicit_optional = true
warn_redundant_casts = true
warn_unused_ignores = true
warn_no_return = true
warn_unreachable = true
strict_equality = true

[[tool.mypy.overrides]]
module = "tests.*"
ignore_errors = true  # Be lenient with tests initially
```

### Phase 6: Advanced Rules (Week 9-10)
**Goal**: Enable advanced linting for long-term code quality

#### 6.1 Final Ruff Configuration
```toml
[tool.ruff]
select = [
    "ALL",  # Enable all rules
]
ignore = [
    "D",     # pydocstyle (documentation)
    "ANN",   # flake8-annotations (too strict initially)
    "COM",   # flake8-commas
    "ERA",   # eradicate (commented code)
    "FIX",   # flake8-fixme
    "TD",    # flake8-todos
    "S101",  # assert used
    "PLR",   # pylint refactor
    "C90",   # mccabe complexity
]

[tool.ruff.pylint]
max-args = 7
max-branches = 15
```

## Implementation Commands

### Setup Script (run once)
```bash
#!/bin/bash
# setup-linting.sh

echo "Setting up incremental linting..."

# Install/update tools
pdm add --dev ruff pre-commit

# Install pre-commit hooks
pdm run pre-commit install

# Run initial formatting
pdm run ruff format src tests

# Fix basic issues
pdm run ruff check src tests --fix

echo "Initial setup complete!"
```

### Daily Development Commands
```bash
# Check for issues
pdm run ruff check src tests

# Auto-fix issues
pdm run ruff check src tests --fix

# Format code
pdm run ruff format src tests

# Type check
pdm run pyright
pdm run mypy src

# Run all checks
pdm run pre-commit run --all-files
```

### CI/CD Integration
```yaml
# .github/workflows/lint.yml
name: Lint and Type Check

on: [push, pull_request]

jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: pdm-project/setup-pdm@v3
      - name: Install dependencies
        run: pdm install --dev
      - name: Run Ruff
        run: pdm run ruff check src tests
      - name: Run Pyright
        run: pdm run pyright
      - name: Run Mypy
        run: pdm run mypy src
```

## Migration Strategy for Existing Code

### 1. Baseline Measurement
```bash
# Count current issues (don't fix yet)
pdm run ruff check src tests --statistics
```

### 2. Module-by-Module Approach
Start with:
1. Utility modules (least dependencies)
2. Type models and dataclasses
3. Service layer
4. API layer
5. CLI and main entry points

### 3. Type Annotation Strategy
```python
# Before
def process_data(data):
    return data.strip().lower()

# Phase 1: Basic types
def process_data(data: str) -> str:
    return data.strip().lower()

# Phase 2: More specific types
from typing import Optional

def process_data(data: Optional[str]) -> Optional[str]:
    if data is None:
        return None
    return data.strip().lower()
```

## Monitoring Progress

### Weekly Metrics
1. Number of type errors: `pdm run pyright --statistics`
2. Linting issues: `pdm run ruff check src tests --statistics`
3. Code coverage with types: `pdm run mypy src --html-report mypy-report`

### Success Criteria
- Phase 1: All code formatted consistently
- Phase 2: No unused imports
- Phase 3: 50% of functions have type hints
- Phase 4: No critical code quality issues
- Phase 5: 90% of functions have complete type hints
- Phase 6: Full compliance with selected rules

## Rollback Plan

If any phase causes too many issues:

1. Revert configuration changes
2. Add problematic rules to ignore list
3. Fix issues in smaller batches
4. Consider rule-specific exceptions

Example:
```toml
[tool.ruff.per-file-ignores]
"src/legacy/*.py" = ["ALL"]  # Ignore legacy code temporarily
"tests/*.py" = ["ANN", "S101"]  # Relax rules for tests
```

## Quick Reference Card

### Essential Commands
```bash
# Format everything
pdm run ruff format .

# Check and auto-fix
pdm run ruff check . --fix

# Type check
pdm run pyright

# Run pre-commit
pdm run pre-commit run --all-files

# Check specific rule
pdm run ruff check . --select F401  # unused imports
```

### Common Fixes
```python
# Unused import
# ruff: noqa: F401  # Use sparingly!

# Type ignore
result = complex_function()  # type: ignore[no-any-return]

# Disable for block
# fmt: off
complex_code = [1,2,3]
# fmt: on
```

## Next Steps

1. Review and adjust timeline based on team capacity
2. Create team training materials
3. Set up automated metrics dashboard
4. Schedule regular code quality reviews
5. Document team-specific conventions

Remember: The goal is sustainable improvement, not perfection overnight!