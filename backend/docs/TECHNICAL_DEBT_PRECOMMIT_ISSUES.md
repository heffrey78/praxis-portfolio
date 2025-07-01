# Technical Debt: Pre-commit Hook Issues

This document tracks pre-commit hook issues that need to be addressed gradually.

## Overview

As of 2025-01-27, all Ruff linting issues have been resolved. The remaining issues are:
- **MyPy**: 237 type checking errors (reduced from 240)
- **Pyright**: 1131 type warnings (reduced from 1138)

All critical runtime issues (datetime, exception handling, path operations) have been fixed.

## Progress Made

1. Fixed all datetime timezone issues (DTZ003/DTZ005)
2. Fixed all exception handling with proper 'from' chains (B904)
3. Fixed all Path.open() usage (PTH123)
4. Fixed combined with statements (SIM117)
5. Fixed initial type annotation issues in key modules
6. Added type assertions to help MyPy with None-checking

## Remaining Type Issues

The remaining 237 MyPy errors are primarily:
- Context type mismatches (PipelineContext vs ExecutionContext)
- Complex type inference in plugin system
- Missing type annotations in legacy code
- Attribute access on union types

These require careful module-by-module resolution to avoid breaking changes.

## Critical Issues (Fix First)

### 1. Datetime Timezone Issues (DTZ003/DTZ005)
These can cause timezone-related bugs in production.

**Files affected:**
- `src/api/pipeline_event_handler.py`
- `src/cli/interactive_pipeline_executor.py` (multiple instances)
- `src/plugins/core/agent/conversation_state.py`
- `src/testing/dialogue_test_framework.py` (multiple instances)
- `tests/cli/test_interactive_pipeline_executor.py`
- `tests/unit/test_dag_executor_suspend.py`
- `src/graphql/resolvers/agent_session_resolver.py`

**Fix:** Replace `datetime.now()` with `datetime.now(timezone.utc)` and `datetime.utcnow()` with `datetime.now(timezone.utc)`

### 2. Exception Handling (B904)
Missing `from err` in exception chains makes debugging harder.

**Files affected:**
- `src/api/agent_sessions.py` (9 instances)
- `src/cli/interactive_pipeline_executor.py` (2 instances)
- `src/graphql/resolvers/agent_session_resolver.py`

**Fix:** Add `from e` or `from err` to all raise statements in except blocks

## Important Issues

### 3. Path Operations (PTH123)
Use `Path.open()` instead of `open()` for better path handling.

**Files affected:**
- `src/core/agent_spec.py` (4 instances)
- `src/plugins/core/agent/*.py` (multiple files)
- `src/testing/dialogue_test_framework.py`
- Various test files

### 4. Code Style (SIM117)
Combine nested `with` statements for cleaner code.

**Files affected:**
- Multiple test files

## Type Checking Issues

The mypy/pyright issues are numerous (100+) and include:
- Missing type annotations
- Incompatible method signatures
- Attribute access on potentially None types
- Method override issues

These should be addressed module by module to avoid introducing bugs.

## Recommendations

1. **Phase 1** (Immediate): Fix critical datetime issues to prevent bugs
2. **Phase 2** (Next Sprint): Fix exception handling for better debugging
3. **Phase 3** (Ongoing): Address type checking issues module by module
4. **Phase 4** (Low Priority): Fix code style issues

## Tracking Progress

Use the following command to check current status:
```bash
pdm run pre-commit run --hook-stage manual --all-files
```

To auto-fix what's possible:
```bash
pdm run ruff check src tests --fix --unsafe-fixes
```