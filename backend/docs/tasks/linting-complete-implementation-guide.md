# Complete Linting Implementation Guide v2.0

## Table of Contents
1. [Pre-Implementation Checklist](#pre-implementation-checklist)
2. [Phase 0: Environment Setup & Baseline](#phase-0-environment-setup--baseline)
3. [Phase 1: Foundation with Ruff](#phase-1-foundation-with-ruff)
4. [Phase 2: Import Management](#phase-2-import-management)
5. [Phase 3: Basic Type Checking](#phase-3-basic-type-checking)
6. [Phase 4: Code Quality Rules](#phase-4-code-quality-rules)
7. [Phase 5: Strict Type Checking](#phase-5-strict-type-checking)
8. [Phase 6: Advanced Rules](#phase-6-advanced-rules)
9. [Supporting Documentation](#supporting-documentation)
10. [Rollback Procedures](#rollback-procedures)

## Pre-Implementation Checklist

### Required Files to Create
```bash
# Create directory structure first
mkdir -p backend/scripts/linting
mkdir -p backend/metrics/baseline
mkdir -p backend/.github/workflows
mkdir -p backend/.github/pull_request_template
mkdir -p backend/docs/linting
```

### Team Preparation
1. Schedule kickoff meeting (include agenda below)
2. Create #linting-help Slack channel
3. Assign linting champion for each team
4. Block calendar for pair programming sessions

## Phase 0: Environment Setup & Baseline

### 0.1 Create Environment Verification Script
**File**: `backend/scripts/linting/verify-environment.sh`

```bash
#!/bin/bash
set -euo pipefail

echo "=== Praxis Linting Environment Verification ==="
echo "Date: $(date)"
echo "User: $(whoami)"
echo "Directory: $(pwd)"

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check we're in the backend directory
if [[ ! -f "pyproject.toml" ]]; then
    echo -e "${RED}ERROR: Not in backend directory. Run from backend root.${NC}"
    exit 1
fi

# Check Python version
python_version=$(python --version 2>&1 | awk '{print $2}')
python_major=$(echo $python_version | cut -d. -f1)
python_minor=$(echo $python_version | cut -d. -f2)

if [[ $python_major -ne 3 ]] || [[ $python_minor -lt 11 ]]; then
    echo -e "${RED}ERROR: Python 3.11+ required, found $python_version${NC}"
    exit 1
else
    echo -e "${GREEN}✓ Python version: $python_version${NC}"
fi

# Check PDM version
if ! command -v pdm &> /dev/null; then
    echo -e "${RED}ERROR: PDM not found. Install with: pip install pdm${NC}"
    exit 1
fi

pdm_version=$(pdm --version 2>&1 | awk '{print $2}')
echo -e "${GREEN}✓ PDM version: $pdm_version${NC}"

# Check git status
if [[ -n $(git status --porcelain) ]]; then
    echo -e "${YELLOW}WARNING: Uncommitted changes detected${NC}"
    echo "Consider committing or stashing changes before proceeding"
fi

current_branch=$(git branch --show-current)
echo "Current branch: $current_branch"

# Check if virtual environment exists
if [[ ! -d ".venv" ]]; then
    echo -e "${YELLOW}Creating virtual environment...${NC}"
    pdm install
fi

echo -e "${GREEN}✓ Environment verification complete${NC}"
```

### 0.2 Create Baseline Metrics Capture Script
**File**: `backend/scripts/linting/capture-baseline.sh`

```bash
#!/bin/bash
set -euo pipefail

echo "=== Capturing Baseline Metrics ==="
timestamp=$(date +%Y%m%d_%H%M%S)
baseline_dir="metrics/baseline/$timestamp"

mkdir -p "$baseline_dir"

# Capture file statistics
echo "Counting Python files..."
find src -name "*.py" -type f | wc -l > "$baseline_dir/file-count.txt"
find tests -name "*.py" -type f | wc -l > "$baseline_dir/test-file-count.txt"

# Count lines of code
echo "Counting lines of code..."
find src -name "*.py" -type f -exec wc -l {} + | tail -1 | awk '{print $1}' > "$baseline_dir/loc-src.txt"
find tests -name "*.py" -type f -exec wc -l {} + | tail -1 | awk '{print $1}' > "$baseline_dir/loc-tests.txt"

# Count functions and classes
echo "Counting definitions..."
grep -r "^def " src --include="*.py" | wc -l > "$baseline_dir/function-count.txt"
grep -r "^class " src --include="*.py" | wc -l > "$baseline_dir/class-count.txt"

# Try to capture current linting state (may fail, that's OK)
echo "Attempting current linting checks..."

# Ruff check (if available)
if command -v ruff &> /dev/null; then
    ruff check src tests --statistics 2>&1 > "$baseline_dir/ruff-baseline.txt" || true
else
    echo "Ruff not installed" > "$baseline_dir/ruff-baseline.txt"
fi

# Mypy check (if available)
if pdm run which mypy &> /dev/null 2>&1; then
    pdm run mypy src --ignore-missing-imports 2>&1 > "$baseline_dir/mypy-baseline.txt" || true
else
    echo "Mypy not configured" > "$baseline_dir/mypy-baseline.txt"
fi

# Pyright check (if available)
if pdm run which pyright &> /dev/null 2>&1; then
    pdm run pyright --stats 2>&1 > "$baseline_dir/pyright-baseline.txt" || true
else
    echo "Pyright not configured" > "$baseline_dir/pyright-baseline.txt"
fi

# Create summary
cat > "$baseline_dir/summary.json" << EOF
{
  "timestamp": "$timestamp",
  "python_files": $(cat "$baseline_dir/file-count.txt"),
  "test_files": $(cat "$baseline_dir/test-file-count.txt"),
  "source_lines": $(cat "$baseline_dir/loc-src.txt"),
  "test_lines": $(cat "$baseline_dir/loc-tests.txt"),
  "functions": $(cat "$baseline_dir/function-count.txt"),
  "classes": $(cat "$baseline_dir/class-count.txt")
}
EOF

echo "Baseline captured in: $baseline_dir"
echo "Creating symlink to latest..."
ln -sfn "$timestamp" "metrics/baseline/latest"

echo "✓ Baseline capture complete"
```

### 0.3 Create Git Branch and Initial Commit
```bash
# Commands to run:
cd backend
./scripts/linting/verify-environment.sh
./scripts/linting/capture-baseline.sh

# Create implementation branch
git checkout -b chore/linting-implementation
git add scripts/linting/
git add metrics/baseline/
git commit -m "chore: add linting implementation scripts and baseline metrics"
```

## Phase 1: Foundation with Ruff

### 1.1 Install Ruff and Update Dependencies
**File**: `backend/scripts/linting/phase1-setup.sh`

```bash
#!/bin/bash
set -euo pipefail

echo "=== Phase 1: Installing Ruff and Dependencies ==="

# Add development dependencies
echo "Installing Ruff..."
pdm add --dev ruff==0.8.3

echo "Installing pre-commit..."
pdm add --dev pre-commit==3.8.0

echo "Installing type stubs..."
pdm add --dev \
    types-PyYAML \
    types-requests \
    types-pytz \
    pandas-stubs || echo "Note: Some stubs may not be available"

echo "✓ Dependencies installed"
```

### 1.2 Create Ruff Configuration
**File**: Update `backend/pyproject.toml` (append to existing file)

```toml
# === LINTING CONFIGURATION ===

[tool.ruff]
target-version = "py311"
line-length = 88
cache-dir = ".ruff_cache"

# Start with minimal rules for Phase 1
extend-select = [
    "F",     # Pyflakes (basic errors)
    "E4",    # Import errors
    "E7",    # Statement errors
    "E9",    # Runtime errors
]

# Exclude directories
exclude = [
    ".git",
    ".ruff_cache",
    ".venv",
    "__pycache__",
    "*.egg-info",
    ".pytest_cache",
    ".mypy_cache",
    "build",
    "dist",
    "migrations",
    "venv",
]

# Format settings
[tool.ruff.format]
quote-style = "double"
indent-style = "space"
skip-magic-trailing-comma = false

# Import sorting (isort compatibility)
[tool.ruff.lint.isort]
known-first-party = ["src"]
section-order = ["future", "standard-library", "third-party", "first-party", "local-folder"]

# Per-file overrides
[tool.ruff.lint.per-file-ignores]
"__init__.py" = ["F401", "F403"]  # Allow unused and star imports
"tests/*" = ["F841"]  # Allow unused variables in tests
```

### 1.3 Create Pre-commit Configuration
**File**: `backend/.pre-commit-config.yaml`

```yaml
# Pre-commit hooks for Praxis
# Install: pdm run pre-commit install
# Run manually: pdm run pre-commit run --all-files

repos:
  # Ruff - Fast Python linter and formatter
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.8.3
    hooks:
      - id: ruff
        name: Ruff Linter
        args: [--fix, --exit-non-zero-on-fix]
        types_or: [python, pyi]
      
      - id: ruff-format
        name: Ruff Formatter
        types_or: [python, pyi]

  # Standard pre-commit hooks
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v5.0.0
    hooks:
      - id: trailing-whitespace
        exclude: \.(md|rst|txt)$
      - id: end-of-file-fixer
        exclude: \.(md|rst|txt)$
      - id: check-yaml
        args: [--unsafe]  # Allow custom tags
      - id: check-added-large-files
        args: [--maxkb=1000]
      - id: check-merge-conflict
      - id: check-toml
      - id: debug-statements
        exclude: ^tests/

# Local hooks
- repo: local
  hooks:
    - id: no-print-statements
      name: No print statements in source
      entry: 'print\('
      language: pygrep
      types: [python]
      exclude: ^(tests/|src/cli/|scripts/)
```

### 1.4 Create IDE Configuration
**File**: `backend/.vscode/settings.json`

```json
{
    "python.defaultInterpreterPath": ".venv/bin/python",
    "[python]": {
        "editor.formatOnSave": true,
        "editor.codeActionsOnSave": {
            "source.fixAll.ruff": "explicit",
            "source.organizeImports.ruff": "explicit"
        },
        "editor.rulers": [88]
    },
    "ruff.path": [".venv/bin/ruff"],
    "ruff.lint.run": "onSave",
    "ruff.format.args": ["--config=pyproject.toml"],
    "python.analysis.typeCheckingMode": "off",  // Start with off
    "python.analysis.autoImportCompletions": true,
    "python.linting.enabled": false,  // Ruff replaces this
    "python.linting.pylintEnabled": false,
    "python.linting.flake8Enabled": false,
    
    // Hide cache directories
    "files.exclude": {
        "**/.ruff_cache": true,
        "**/.mypy_cache": true,
        "**/.pytest_cache": true,
        "**/__pycache__": true,
        "**/*.pyc": true
    }
}
```

### 1.5 Phase 1 Implementation Script
**File**: `backend/scripts/linting/phase1-implement.sh`

```bash
#!/bin/bash
set -euo pipefail

echo "=== Phase 1: Implementing Basic Linting ==="

# 1. Install pre-commit hooks
echo "Installing pre-commit hooks..."
pdm run pre-commit install

# 2. Create .gitignore entries
echo "Updating .gitignore..."
cat >> .gitignore << 'EOF'

# Linting caches
.ruff_cache/
.mypy_cache/
.pyright_cache/
*.pyc
__pycache__/
EOF

# 3. Run initial format (safe - only formatting)
echo "Running initial format..."
pdm run ruff format src tests

# 4. Check for basic errors
echo "Checking for basic errors..."
pdm run ruff check src tests --fix --select F,E4,E7,E9

# 5. Run pre-commit on all files
echo "Running pre-commit hooks..."
pdm run pre-commit run --all-files || true

# 6. Generate report
report_file="metrics/phase1-report.md"
cat > "$report_file" << EOF
# Phase 1 Implementation Report
Date: $(date)

## Changes Made
- Installed Ruff v0.8.3
- Configured basic error detection (F, E4, E7, E9)
- Set up pre-commit hooks
- Formatted all Python files
- Fixed auto-fixable issues

## Statistics
\`\`\`
$(pdm run ruff check src tests --statistics 2>&1 || true)
\`\`\`

## Next Steps
- Review and commit changes
- Monitor team feedback
- Prepare for Phase 2 (import management)
EOF

echo "✓ Phase 1 implementation complete"
echo "Report generated: $report_file"
```

### 1.6 Communication Template for Phase 1
**File**: `backend/docs/linting/phase1-announcement.md`

```markdown
# Team Announcement: Linting Phase 1 Starting [DATE]

Hi team,

We're beginning Phase 1 of our incremental linting implementation to improve code quality and consistency.

## What's Happening
- Installing Ruff as our primary Python linter
- Setting up automatic code formatting
- Enabling basic error detection only (syntax errors, undefined names)

## What You Need to Do

### Before [DATE]
1. Pull the latest main branch
2. Run: `pdm install --dev` to get new dependencies
3. Configure your IDE (instructions in `.vscode/settings.json`)

### On [DATE]
1. Pull the `chore/linting-implementation` branch
2. Run: `pdm run pre-commit install`
3. Your commits will now auto-format code

## Getting Help
- Slack: #linting-help
- Office hours: [DATE] 2-3 PM
- Pair programming: Book time with [CHAMPION_NAME]

## FAQ

**Q: Will this break my existing code?**
A: No, Phase 1 only formats code and catches actual errors.

**Q: What if I get errors on commit?**
A: Run `pdm run ruff format . && pdm run ruff check . --fix`

**Q: Can I disable this for a specific file?**
A: Yes, add `# ruff: noqa` at the top of the file (use sparingly!)

Thanks for your cooperation in improving our codebase!
```

## Phase 2: Import Management

### 2.1 Update Ruff Configuration for Imports
**File**: Update the `[tool.ruff]` section in `backend/pyproject.toml`

```toml
[tool.ruff]
# ... existing config ...

extend-select = [
    "F",     # Pyflakes (basic errors)
    "E4",    # Import errors
    "E7",    # Statement errors  
    "E9",    # Runtime errors
    # === PHASE 2 ADDITIONS ===
    "I",     # isort (import sorting)
    "F401",  # Unused imports
    "TCH",   # Type checking imports
]

[tool.ruff.lint.flake8-type-checking]
enforce-type-checking-imports = true  # Move type-only imports to TYPE_CHECKING
```

### 2.2 Import Cleanup Script
**File**: `backend/scripts/linting/phase2-imports.sh`

```bash
#!/bin/bash
set -euo pipefail

echo "=== Phase 2: Import Management ==="

# 1. Backup current state
echo "Creating backup..."
git add -A
git stash push -m "backup-before-phase2"

# 2. Fix unused imports
echo "Removing unused imports..."
pdm run ruff check src tests --select F401 --fix

# 3. Sort imports
echo "Sorting imports..."
pdm run ruff check src tests --select I --fix

# 4. Move type-checking imports
echo "Optimizing type-checking imports..."
pdm run ruff check src tests --select TCH --fix

# 5. Check for remaining issues
echo "Checking for remaining import issues..."
remaining_issues=$(pdm run ruff check src tests --select F401,I,TCH 2>&1 | grep -c "error" || true)

if [[ $remaining_issues -gt 0 ]]; then
    echo "⚠️  $remaining_issues import issues require manual fixes"
    pdm run ruff check src tests --select F401,I,TCH
fi

# 6. Generate report
cat > "metrics/phase2-report.md" << EOF
# Phase 2 Implementation Report
Date: $(date)

## Import Cleanup Results
- Unused imports removed: $(git diff --stat | grep -E "deletion|insertion" | wc -l || echo "0")
- Files affected: $(git diff --name-only | wc -l)

## Remaining Issues
\`\`\`
$(pdm run ruff check src tests --select F401,I,TCH 2>&1 || echo "None")
\`\`\`
EOF

echo "✓ Phase 2 import cleanup complete"
```

### 2.3 Common Import Patterns Guide
**File**: `backend/docs/linting/import-patterns.md`

```markdown
# Import Patterns Guide

## Correct Import Order (Enforced by Ruff)
```python
# 1. Future imports
from __future__ import annotations

# 2. Standard library
import os
import sys
from pathlib import Path

# 3. Third-party packages
import pandas as pd
from pydantic import BaseModel

# 4. Local application imports
from src.core import Pipeline
from src.utils import logger

# 5. Relative imports (in sub-modules)
from . import models
from ..core import base
```

## Type Checking Imports
```python
# BEFORE: Runtime import for type hints only
from expensive_module import ExpensiveClass

def process(obj: ExpensiveClass) -> None:
    pass

# AFTER: TYPE_CHECKING import
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from expensive_module import ExpensiveClass

def process(obj: "ExpensiveClass") -> None:
    pass
```

## Handling Circular Imports
```python
# module_a.py
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .module_b import ClassB

class ClassA:
    def use_b(self, b: "ClassB") -> None:
        pass

# module_b.py
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .module_a import ClassA

class ClassB:
    def use_a(self, a: "ClassA") -> None:
        pass
```
```

## Phase 3: Basic Type Checking

### 3.1 Configure Pyright for Standard Mode
**File**: `backend/pyrightconfig.json`

```json
{
    "include": ["src", "tests"],
    "exclude": [
        "**/node_modules",
        "**/__pycache__",
        ".venv",
        "venv",
        ".ruff_cache",
        ".mypy_cache"
    ],
    "defineConstant": {
        "DEBUG": true
    },
    "typeCheckingMode": "standard",
    "pythonVersion": "3.11",
    "pythonPlatform": "Linux",
    "reportMissingImports": "warning",
    "reportMissingTypeStubs": false,
    "reportUnknownParameterType": "warning",
    "reportUnknownReturnType": "warning", 
    "reportUnknownVariableType": "warning",
    "reportUnknownMemberType": false,
    "reportGeneralTypeIssues": "warning",
    "reportOptionalMemberAccess": "warning",
    "reportOptionalCall": "warning",
    "reportOptionalIterable": "warning",
    "reportOptionalContextManager": "warning",
    "reportOptionalOperand": "warning",
    "reportUntypedFunctionDecorator": false,
    "reportUntypedClassDecorator": false,
    "reportUntypedBaseClass": false,
    "reportInvalidTypeVarUse": "warning",
    "reportInvalidStubStatement": "error",
    "reportIncompleteStub": "warning",
    "reportUnsupportedDunderAll": "warning",
    "reportConstantRedefinition": "error",
    "reportIncompatibleMethodOverride": "error",
    "reportIncompatibleVariableOverride": "error",
    "reportOverlappingOverload": "error",
    "reportMissingParameterType": false,  # Too strict for now
    "reportMissingReturnType": false,     # Too strict for now
    "executionEnvironments": [
        {
            "root": "src",
            "pythonVersion": "3.11",
            "extraPaths": []
        },
        {
            "root": "tests", 
            "pythonVersion": "3.11",
            "extraPaths": ["src"]
        }
    ]
}
```

### 3.2 Type Annotation Guide
**File**: `backend/docs/linting/type-annotation-guide.md`

```markdown
# Type Annotation Guide - Phase 3

## Priority Order for Adding Types

### 1. Public API Functions (MUST annotate)
```python
# Before
def process_pipeline(name, config):
    return Pipeline(name, config)

# After  
from typing import Optional
from src.models import PipelineConfig, Pipeline

def process_pipeline(name: str, config: Optional[PipelineConfig] = None) -> Pipeline:
    return Pipeline(name, config)
```

### 2. Data Classes and Models (MUST annotate)
```python
# Before
class TaskResult:
    def __init__(self, task_id, status, data):
        self.task_id = task_id
        self.status = status
        self.data = data

# After
from dataclasses import dataclass
from typing import Any, Literal

@dataclass
class TaskResult:
    task_id: str
    status: Literal["pending", "running", "completed", "failed"]
    data: dict[str, Any]
```

### 3. Functions with Complex Logic (SHOULD annotate)
```python
# Before
def merge_configs(base, override, deep=True):
    # complex merging logic
    pass

# After
from typing import TypeVar, Optional

ConfigType = TypeVar("ConfigType", bound=dict)

def merge_configs(
    base: ConfigType,
    override: ConfigType,
    deep: bool = True
) -> ConfigType:
    # complex merging logic
    pass
```

## Common Type Patterns

### Optional Parameters
```python
from typing import Optional

# Explicit Optional for clarity
def fetch_data(url: str, timeout: Optional[float] = None) -> bytes:
    pass
```

### Collection Types
```python
# Be specific with collection types
def process_items(items: list[str]) -> dict[str, int]:
    return {item: len(item) for item in items}

# For mixed types, use Union
from typing import Union

def parse_value(val: Union[str, int, float]) -> float:
    return float(val)
```

### Callable Types
```python
from typing import Callable

def register_handler(
    event: str,
    handler: Callable[[dict[str, Any]], None]
) -> None:
    pass
```

### Protocol Types (Duck Typing)
```python
from typing import Protocol

class Runnable(Protocol):
    def run(self) -> None: ...

def execute(task: Runnable) -> None:
    task.run()
```

## What NOT to Annotate in Phase 3

1. Private methods (unless complex)
2. Lambda functions
3. Comprehensions
4. Test fixtures (unless shared)
5. Script-level code

## Gradual Typing Strategy

```python
# Step 1: Start with Any for complex types
from typing import Any

def complex_function(data: Any) -> Any:
    # TODO: Refine types in Phase 5
    pass

# Step 2: Use type aliases for clarity
JsonData = dict[str, Any]
Headers = dict[str, str]

def api_call(endpoint: str, headers: Headers) -> JsonData:
    pass

# Step 3: Refine in later phases
from typing import TypedDict

class ApiResponse(TypedDict):
    status: int
    data: list[dict[str, str]]
    error: Optional[str]

def api_call(endpoint: str, headers: Headers) -> ApiResponse:
    pass
```
```

### 3.3 Type Checking Implementation Script
**File**: `backend/scripts/linting/phase3-types.sh`

```bash
#!/bin/bash
set -euo pipefail

echo "=== Phase 3: Basic Type Checking ==="

# 1. Install missing type stubs
echo "Checking for missing type stubs..."
pdm run pyright --verifytypes src 2>&1 | grep "is not installed" | \
    sed 's/.*"\(.*\)".*/\1/' | sort -u > missing-stubs.txt || true

if [[ -s missing-stubs.txt ]]; then
    echo "Installing missing stubs..."
    while read stub; do
        echo "  Installing $stub..."
        pdm add --dev "$stub" 2>/dev/null || echo "    Stub $stub not available"
    done < missing-stubs.txt
fi

# 2. Generate type coverage baseline
echo "Generating type coverage baseline..."
mkdir -p metrics/type-coverage

# Use pyright to check type coverage
pdm run pyright --stats > metrics/type-coverage/baseline.txt 2>&1 || true

# 3. Find files needing type annotations
echo "Finding files needing annotations..."
find src -name "*.py" -type f | while read file; do
    # Count functions without return types
    no_return=$(grep -E "^def .+\):" "$file" | grep -v " -> " | wc -l || echo 0)
    if [[ $no_return -gt 0 ]]; then
        echo "$file: $no_return functions without return types"
    fi
done > metrics/type-coverage/functions-need-types.txt

# 4. Create type annotation tasks
echo "Creating type annotation task list..."
cat > metrics/type-coverage/annotation-tasks.md << 'EOF'
# Type Annotation Tasks

## Priority 1: Public APIs
$(find src -name "*.py" -path "*/api/*" -o -path "*/graphql/*" | sort)

## Priority 2: Core Services  
$(find src -name "*.py" -path "*/services/*" -o -path "*/core/*" | sort)

## Priority 3: Models and Types
$(find src -name "*.py" -path "*/models/*" -o -path "*/types/*" | sort)

## Priority 4: Utilities
$(find src -name "*.py" -path "*/utils/*" | sort)

## Priority 5: CLI and Scripts
$(find src -name "*.py" -path "*/cli/*" | sort)
EOF

# 5. Run initial type check
echo "Running initial type check..."
pdm run pyright > metrics/type-coverage/initial-check.txt 2>&1 || true

errors=$(grep -c "error" metrics/type-coverage/initial-check.txt || echo 0)
warnings=$(grep -c "warning" metrics/type-coverage/initial-check.txt || echo 0)

echo "✓ Phase 3 setup complete"
echo "  Errors: $errors"
echo "  Warnings: $warnings"
echo "  See metrics/type-coverage/ for details"
```

## Phase 4: Code Quality Rules

### 4.1 Enable Code Quality Checks
**File**: Update `backend/pyproject.toml`

```toml
[tool.ruff]
extend-select = [
    # ... previous selections ...
    # === PHASE 4 ADDITIONS ===
    "B",     # flake8-bugbear (bug detection)
    "C4",    # flake8-comprehensions
    "DTZ",   # flake8-datetimez (timezone awareness)
    "ISC",   # flake8-implicit-str-concat
    "PIE",   # flake8-pie (misc lints)
    "PT",    # flake8-pytest-style
    "RET",   # flake8-return
    "SIM",   # flake8-simplify
    "TID",   # flake8-tidy-imports
    "ARG",   # flake8-unused-arguments
    "PTH",   # flake8-use-pathlib
]

# Phase 4 specific ignores
[tool.ruff.lint.extend-ignore]
"RET504" = true  # Unnecessary variable assignment before return
"SIM108" = true  # Use ternary operator (sometimes less readable)
"ARG002" = true  # Unused method argument (common in overrides)

[tool.ruff.lint.flake8-pytest-style]
fixture-parentheses = true
mark-parentheses = true

[tool.ruff.lint.flake8-tidy-imports]
ban-relative-imports = "parents"  # Ban relative imports from parent modules
```

### 4.2 Code Quality Patterns Guide
**File**: `backend/docs/linting/code-quality-patterns.md`

```markdown
# Code Quality Patterns - Phase 4

## Common Issues and Fixes

### 1. Use Pathlib Instead of os.path
```python
# ❌ Bad
import os
config_path = os.path.join(os.path.dirname(__file__), "config.yaml")

# ✅ Good  
from pathlib import Path
config_path = Path(__file__).parent / "config.yaml"
```

### 2. Simplify Boolean Comparisons
```python
# ❌ Bad
if result == True:
    pass
    
if len(items) > 0:
    pass

# ✅ Good
if result:
    pass
    
if items:
    pass
```

### 3. Use Set Comprehensions
```python
# ❌ Bad
unique_ids = list(set([item.id for item in items]))

# ✅ Good
unique_ids = list({item.id for item in items})
```

### 4. Avoid Mutable Default Arguments
```python
# ❌ Bad
def process(items=[]):
    items.append("new")
    return items

# ✅ Good
def process(items=None):
    if items is None:
        items = []
    items.append("new")
    return items
```

### 5. Explicit Return Statements
```python
# ❌ Bad
def get_value(key):
    if key in cache:
        return cache[key]
    # Implicit None return

# ✅ Good
def get_value(key):
    if key in cache:
        return cache[key]
    return None  # Explicit
```

### 6. Timezone-Aware Datetimes
```python
# ❌ Bad
from datetime import datetime
now = datetime.now()

# ✅ Good
from datetime import datetime, timezone
now = datetime.now(timezone.utc)

# Or with pytz
import pytz
now = datetime.now(pytz.UTC)
```

### 7. Proper Exception Handling
```python
# ❌ Bad
try:
    process()
except:
    pass

# ✅ Good
try:
    process()
except SpecificException as e:
    logger.error(f"Process failed: {e}")
    raise
```

### 8. Use Context Managers
```python
# ❌ Bad
f = open("file.txt")
content = f.read()
f.close()

# ✅ Good
with open("file.txt") as f:
    content = f.read()
```

### 9. Simplify Conditionals
```python
# ❌ Bad
if condition:
    return True
else:
    return False

# ✅ Good  
return condition

# ❌ Bad
result = None
if condition:
    result = "yes"
else:
    result = "no"

# ✅ Good
result = "yes" if condition else "no"
```

### 10. Proper Test Patterns
```python
# ❌ Bad
def test_something():
    assert function() == True

# ✅ Good
def test_something():
    assert function() is True
    
# ❌ Bad
@pytest.fixture()
def data():
    return [1, 2, 3]

# ✅ Good
@pytest.fixture
def data():
    return [1, 2, 3]
```
```

## Phase 5: Strict Type Checking

### 5.1 Enable Strict Type Checking
**File**: Update `backend/pyrightconfig.json`

```json
{
    "include": ["src"],
    "exclude": ["tests", "scripts", "migrations"],
    "typeCheckingMode": "strict",
    "pythonVersion": "3.11",
    "reportMissingImports": "error",
    "reportMissingTypeStubs": "warning",
    "reportMissingModuleSource": "error",
    "reportInvalidTypeForm": "error",
    "reportUndefinedVariable": "error",
    "reportAssertAlwaysTrue": "error",
    "reportInvalidStringEscapeSequence": "error",
    "reportMissingParameterType": "error",  
    "reportMissingReturnType": "error",
    "reportUnknownParameterType": "error",
    "reportUnknownReturnType": "error",
    "reportUnknownVariableType": "error",
    "reportUnknownMemberType": "warning",  
    "reportUnknownArgumentType": "warning",
    "reportUnknownLambdaType": "none",
    "reportImportCycles": "warning",
    "reportUnusedImport": "warning",
    "reportUnusedClass": "warning",
    "reportUnusedFunction": "warning",
    "reportUnusedVariable": "warning",
    "reportDuplicateImport": "error",
    "reportWildcardImportFromLibrary": "error",
    "reportOptionalMemberAccess": "error",
    "reportOptionalCall": "error",
    "reportOptionalIterable": "error",
    "reportOptionalContextManager": "error",
    "reportOptionalOperand": "error",
    "reportTypedDictNotRequiredAccess": "error",
    "reportPrivateImportUsage": "error",
    "reportConstantRedefinition": "error",
    "reportIncompatibleMethodOverride": "error",
    "reportIncompatibleVariableOverride": "error",
    "reportOverlappingOverload": "error",
    "reportPossiblyUnboundVariable": "error",
    "reportMissingTypeArgument": "warning",
    "reportCallInDefaultInitializer": "error",
    "reportUnnecessaryIsInstance": "warning",
    "reportUnnecessaryCast": "warning",
    "reportUnnecessaryComparison": "warning",
    "reportUnnecessaryContains": "warning",
    "reportUnusedCallResult": "none",
    "reportUnusedCoroutine": "error",
    "reportUnusedExpression": "warning",
    "reportMatchNotExhaustive": "error",
    "reportShadowedImports": "warning",
    "executionEnvironments": [
        {
            "root": "src",
            "strict": ["src/core", "src/api", "src/services"],
            "pythonVersion": "3.11",
            "pythonPlatform": "Linux"
        }
    ]
}
```

### 5.2 Update Mypy Configuration
**File**: Update `backend/pyproject.toml`

```toml
[tool.mypy]
python_version = "3.11"
strict = true
namespace_packages = true
explicit_package_bases = true
ignore_missing_imports = false

# Strict settings
disallow_untyped_calls = true
disallow_untyped_defs = true  
disallow_incomplete_defs = true
check_untyped_defs = true
disallow_untyped_decorators = true
disallow_any_unimported = true
disallow_any_expr = false  # Too strict
disallow_any_decorated = false  # Too strict
disallow_any_explicit = false
disallow_any_generics = true
disallow_subclassing_any = true

# Warnings
warn_return_any = true
warn_unused_configs = true
warn_redundant_casts = true
warn_unused_ignores = true
warn_no_return = true
warn_unreachable = true

# Error output
show_error_context = true
show_column_numbers = true
show_error_codes = true
pretty = true

# Per-module options
[[tool.mypy.overrides]]
module = "tests.*"
disallow_untyped_defs = false
disallow_untyped_calls = false

[[tool.mypy.overrides]]
module = [
    "yt_dlp.*",
    "whisper.*",
    "feedparser.*",
    "agno.*",
]
ignore_missing_imports = true
```

## Phase 6: Advanced Rules

### 6.1 Enable All Ruff Rules with Selective Ignores
**File**: Update `backend/pyproject.toml`

```toml
[tool.ruff]
# Enable all rules
extend-select = ["ALL"]

# Disable specific rule categories
ignore = [
    # Documentation (enable later)
    "D",      # pydocstyle
    "DOC",    # pydoclint
    
    # Too strict or opinionated
    "ANN101", # Missing type annotation for self
    "ANN102", # Missing type annotation for cls
    "ANN401", # Dynamically typed expressions (Any)
    "COM812", # Trailing comma missing
    "DJ",     # Django specific (not applicable)
    "FBT",    # Boolean trap
    "PD",     # Pandas specific
    
    # Conflicts with other tools
    "CPY",    # Copyright notices
    "ERA",    # Commented code
    "T20",    # Print statements (handled by custom rule)
    
    # Project-specific
    "PLR0913", # Too many arguments
    "PLR2004", # Magic values
    "S101",    # Assert used (OK in non-prod code)
]

# Complexity limits
[tool.ruff.lint.mccabe]
max-complexity = 15

[tool.ruff.lint.pylint]
max-args = 7
max-branches = 12
max-returns = 6
max-statements = 50
max-nested-blocks = 4
max-public-methods = 20
max-bool-expr = 5

# Security settings
[tool.ruff.lint.flake8-bandit]
hardcoded-password-func-list = ["password", "passwd", "pwd", "secret", "token", "key"]

# Naming conventions
[tool.ruff.lint.pep8-naming]
classmethod-decorators = ["classmethod", "pydantic.validator"]
staticmethod-decorators = ["staticmethod"]
```

## Supporting Documentation

### Team Communication Templates
**File**: `backend/docs/linting/communication-templates.md`

```markdown
# Communication Templates

## Slack Daily Updates

### Start of Phase
```
🚀 **Linting Phase [X] Starting Today**

What's new:
• [Rule category] enabled
• [Expected impact]

Quick fixes:
```bash
pdm run ruff check . --fix
```

Need help? → #linting-help or book time: [calendar link]
```

### End of Phase
```
✅ **Linting Phase [X] Complete**

Results:
• Files updated: [count]
• Issues fixed: [count]  
• Time saved: [estimate]

Next: Phase [X+1] starts [date]
```

## PR Description Template

```markdown
## Linting Implementation: Phase [X]

### Summary
Implementing Phase [X] of our incremental linting strategy.

### Changes
- [ ] Updated tool configuration
- [ ] Ran automated fixes
- [ ] Manual fixes for [count] issues
- [ ] Updated documentation

### Metrics
| Metric | Before | After |
|--------|--------|-------|
| Total issues | X | Y |
| Files affected | X | Y |
| Type coverage | X% | Y% |

### Testing
- [ ] All tests pass
- [ ] No functional changes
- [ ] Performance impact: [None/Minimal/Measured]

### Review Focus
Please verify:
1. No logic changes in automated fixes
2. Type annotations are accurate
3. Ignores are justified
```
```

### Monitoring Dashboard Script
**File**: `backend/scripts/linting/generate-dashboard.py`

```python
#!/usr/bin/env python3
"""Generate linting metrics dashboard."""

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

def run_command(cmd: List[str]) -> tuple[str, int]:
    """Run command and return output and exit code."""
    try:
        result = subprocess.run(
            cmd, 
            capture_output=True, 
            text=True,
            check=False
        )
        return result.stdout, result.returncode
    except Exception as e:
        return str(e), 1

def get_ruff_stats() -> Dict[str, Any]:
    """Get Ruff linting statistics."""
    output, code = run_command(["pdm", "run", "ruff", "check", "src", "--statistics"])
    
    stats = {}
    if code == 0 or "Found" in output:
        for line in output.split("\n"):
            if line.strip() and not line.startswith("Found"):
                parts = line.split()
                if len(parts) >= 2 and parts[0].isdigit():
                    count = int(parts[0])
                    rule = parts[1].strip("[]")
                    stats[rule] = count
    
    return stats

def get_type_coverage() -> Dict[str, Any]:
    """Get type checking coverage stats."""
    # Run pyright
    output, _ = run_command(["pdm", "run", "pyright", "--stats"])
    
    coverage = {
        "pyright_errors": 0,
        "pyright_warnings": 0,
        "pyright_info": 0
    }
    
    for line in output.split("\n"):
        if "error" in line.lower():
            coverage["pyright_errors"] += 1
        elif "warning" in line.lower():
            coverage["pyright_warnings"] += 1
        elif "information" in line.lower():
            coverage["pyright_info"] += 1
    
    return coverage

def generate_html_dashboard() -> None:
    """Generate HTML dashboard."""
    timestamp = datetime.now()
    
    # Collect metrics
    metrics = {
        "timestamp": timestamp.isoformat(),
        "ruff": get_ruff_stats(),
        "types": get_type_coverage(),
    }
    
    # Calculate summary
    total_issues = sum(metrics["ruff"].values())
    type_issues = sum(metrics["types"].values())
    
    # Generate HTML
    html = f"""
<!DOCTYPE html>
<html>
<head>
    <title>Linting Dashboard - {timestamp.strftime('%Y-%m-%d %H:%M')}</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        .metric {{ background: #f0f0f0; padding: 10px; margin: 10px 0; }}
        .error {{ color: #d32f2f; }}
        .warning {{ color: #f57c00; }}
        .success {{ color: #388e3c; }}
        table {{ border-collapse: collapse; width: 100%; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
        th {{ background-color: #4CAF50; color: white; }}
    </style>
</head>
<body>
    <h1>Praxis Linting Dashboard</h1>
    <p>Generated: {timestamp.strftime('%Y-%m-%d %H:%M:%S')}</p>
    
    <div class="metric">
        <h2>Summary</h2>
        <p>Total Ruff Issues: <span class="{'error' if total_issues > 100 else 'warning' if total_issues > 10 else 'success'}">{total_issues}</span></p>
        <p>Type Checking Issues: <span class="{'error' if type_issues > 50 else 'warning' if type_issues > 10 else 'success'}">{type_issues}</span></p>
    </div>
    
    <div class="metric">
        <h2>Ruff Issues by Rule</h2>
        <table>
            <tr><th>Rule</th><th>Count</th><th>Description</th></tr>
            {''.join(f'<tr><td>{rule}</td><td>{count}</td><td>{get_rule_name(rule)}</td></tr>' 
                     for rule, count in sorted(metrics["ruff"].items(), key=lambda x: x[1], reverse=True))}
        </table>
    </div>
    
    <div class="metric">
        <h2>Type Coverage</h2>
        <ul>
            <li>Errors: <span class="error">{metrics["types"]["pyright_errors"]}</span></li>
            <li>Warnings: <span class="warning">{metrics["types"]["pyright_warnings"]}</span></li>
            <li>Info: {metrics["types"]["pyright_info"]}</li>
        </ul>
    </div>
    
    <div class="metric">
        <h2>Progress Tracking</h2>
        <p><a href="baseline/latest/summary.json">Baseline Metrics</a></p>
        <p><a href="history/">Historical Trends</a></p>
    </div>
</body>
</html>
"""
    
    # Save files
    metrics_dir = Path("metrics")
    metrics_dir.mkdir(exist_ok=True)
    
    (metrics_dir / "dashboard.html").write_text(html)
    (metrics_dir / f"metrics-{timestamp.strftime('%Y%m%d-%H%M%S')}.json").write_text(
        json.dumps(metrics, indent=2)
    )
    
    print(f"Dashboard generated: metrics/dashboard.html")

def get_rule_name(rule: str) -> str:
    """Get human-readable rule name."""
    rule_names = {
        "F401": "Unused import",
        "F841": "Unused variable", 
        "E501": "Line too long",
        "I001": "Import not sorted",
        "B008": "Function call in default argument",
        # Add more as needed
    }
    return rule_names.get(rule, rule)

if __name__ == "__main__":
    generate_html_dashboard()
```

## Rollback Procedures

### Emergency Rollback Script
**File**: `backend/scripts/linting/emergency-rollback.sh`

```bash
#!/bin/bash
set -euo pipefail

# Emergency rollback script
echo "=== EMERGENCY LINTING ROLLBACK ==="

# 1. Stash current changes
echo "Stashing current changes..."
git stash push -m "emergency-rollback-$(date +%Y%m%d-%H%M%S)"

# 2. Restore configuration files
echo "Restoring original configuration..."
git checkout main -- pyproject.toml pyrightconfig.json .pre-commit-config.yaml

# 3. Clear all caches
echo "Clearing caches..."
rm -rf .ruff_cache .mypy_cache .pytest_cache __pycache__
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
find . -type f -name "*.pyc" -delete 2>/dev/null || true

# 4. Reinstall dependencies
echo "Reinstalling dependencies..."
pdm sync --dev

# 5. Document the rollback
cat > "ROLLBACK-$(date +%Y%m%d-%H%M%S).md" << EOF
# Emergency Rollback Report

Date: $(date)
User: $(whoami)
Branch: $(git branch --show-current)

## Reason for Rollback
[FILL IN]

## Impact
[FILL IN]

## Next Steps
1. Review stashed changes: git stash list
2. Identify root cause
3. Plan remediation

## Stashed Changes
$(git stash list | head -1)
EOF

echo "✓ Rollback complete"
echo "⚠️  IMPORTANT: Document reason in ROLLBACK-*.md file"
```

## Final Implementation Checklist

```markdown
# Linting Implementation Checklist

## Pre-Implementation
- [ ] Run verify-environment.sh
- [ ] Capture baseline metrics
- [ ] Create implementation branch
- [ ] Schedule team kickoff meeting
- [ ] Set up #linting-help Slack channel

## Phase Execution (Repeat for each phase)
- [ ] Send announcement 3 days prior
- [ ] Run phase setup script
- [ ] Apply automated fixes
- [ ] Handle manual fixes
- [ ] Run test suite
- [ ] Generate phase report
- [ ] Create PR with template
- [ ] Get team approval
- [ ] Merge to main
- [ ] Send completion announcement

## Post-Implementation
- [ ] Generate final dashboard
- [ ] Archive metrics
- [ ] Conduct retrospective
- [ ] Update team guidelines
- [ ] Plan maintenance schedule
```

This completes the comprehensive implementation guide with all necessary scripts, configurations, and documentation for a successful incremental linting rollout.