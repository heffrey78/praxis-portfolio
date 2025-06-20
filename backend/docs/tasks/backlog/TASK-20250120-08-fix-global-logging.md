# TASK-20250120-08 - Fix Global Logging Configuration Side Effects
Status: BACKLOG
Priority: LOW
Assignee: TBD
Created: 2025-01-20
Updated: 2025-01-20

## User Story
As a developer integrating Praxis into my application
I want Praxis to not override my application's logging configuration
So that I can control logging behavior and formats in my own application

## Current Problem Understanding

The logging module has problematic global side effects:
1. **Import side effect**: `logging.basicConfig()` called during module import
2. **Root logger hijacking**: Overrides the root logger configuration
3. **Test interference**: Affects test output and logging behavior
4. **Library anti-pattern**: Libraries should not configure logging
5. **Host app conflicts**: Breaks logging in applications using Praxis

This violates Python library best practices - libraries should only configure their own loggers, not the root logger.

### Key Affected Files
- `src/core/logging.py` - Contains global basicConfig call
- Any module importing logging module
- Test files affected by logging changes

## Acceptance Criteria
- [ ] No global logging configuration on import
- [ ] Praxis only configures its own loggers
- [ ] Explicit logging setup function available
- [ ] Applications can control all logging
- [ ] Default behavior reasonable without config
- [ ] Tests have clean logging output
- [ ] Documentation for logging setup

## Gherkin Scenarios

```gherkin
Feature: Library-Friendly Logging

Scenario: No side effects on import
  Given I import praxis modules in my application
  When the modules are loaded
  Then the root logger configuration is unchanged
  And my application's logging still works
  And no unexpected log output appears

Scenario: Explicit logging configuration
  Given I want to use Praxis with specific logging
  When I call configure_logging() explicitly
  Then only Praxis loggers are configured
  And my chosen format is applied
  And other loggers remain unchanged

Scenario: Test isolation
  Given I run Praxis tests
  When each test executes
  Then logging is isolated per test
  And no logging leaks between tests
  And test output is clean

Scenario: Library integration
  Given I use Praxis as a library
  When I configure my own logging
  Then Praxis respects my configuration
  And logs integrate with my format
  And log levels work as expected
```

## Testing & Validation Steps

### Unit Tests Required
- Test no side effects on import
- Test explicit configuration function
- Test logger isolation
- Test with various logging configs
- Test logger hierarchy

### Integration Tests Required
- Test in host application context
- Test with different logging frameworks
- Test concurrent logging
- Test log level propagation

### Manual Testing Checklist
- [ ] Import praxis, check root logger unchanged
- [ ] Run in Flask/Django app, verify compatibility
- [ ] Check test output is clean
- [ ] Verify explicit config works
- [ ] Test with structured logging libs

### Performance Criteria
- Zero performance impact
- No additional memory usage
- Fast logger lookups maintained

## Behavioral Contract

### No Import Side Effects
```python
# src/core/logging.py
import logging

# NO GLOBAL CALLS HERE!
# logging.basicConfig() - REMOVED

def get_logger(name: str) -> logging.Logger:
    """Get a logger for Praxis components."""
    return logging.getLogger(f"praxis.{name}")
```

### Explicit Configuration
```python
def configure_logging(
    level: str = "INFO",
    format: Optional[str] = None,
    handlers: Optional[List[logging.Handler]] = None
) -> None:
    """Configure Praxis logging explicitly."""
    praxis_logger = logging.getLogger("praxis")
    praxis_logger.setLevel(getattr(logging, level))
    
    if not praxis_logger.handlers:
        handler = logging.StreamHandler()
        if format:
            handler.setFormatter(logging.Formatter(format))
        praxis_logger.addHandler(handler)
```

### Logger Factory
```python
class LoggerFactory:
    """Factory for creating properly namespaced loggers."""
    
    @staticmethod
    def get_logger(module_name: str) -> logging.Logger:
        """Get logger with proper namespace."""
        # Convert module path to logger name
        # src.core.foo -> praxis.core.foo
        name = module_name.replace("src.", "praxis.")
        return logging.getLogger(name)
```

## Implementation Plan

### Step 1: Remove global config
1. Find `logging.basicConfig()` call
2. Remove it completely
3. Verify no import side effects

### Step 2: Create logger utilities
```python
# src/core/logger_utils.py
import logging
from typing import Optional

def get_logger(name: str) -> logging.Logger:
    """Get properly namespaced logger."""
    return logging.getLogger(f"praxis.{name}")

def configure_logging(...):
    """Explicit configuration function."""
    # Implementation above
```

### Step 3: Update all logger usage
1. Find all `logger = logging.getLogger()`
2. Update to use `get_logger()`
3. Ensure proper namespacing

### Step 4: Add CLI configuration
```python
# In CLI main
@app.callback()
def main(
    log_level: str = typer.Option("INFO", help="Logging level"),
    log_format: Optional[str] = typer.Option(None, help="Log format")
):
    if log_format or log_level != "INFO":
        configure_logging(level=log_level, format=log_format)
```

### Step 5: Add application hooks
```python
# For FastAPI
def create_app(log_config: Optional[Dict] = None) -> FastAPI:
    if log_config:
        configure_logging(**log_config)
    # ... rest of app creation
```

### Step 6: Update documentation
1. Add logging setup guide
2. Show integration examples
3. Document best practices

### Step 7: Test thoroughly
1. Test imports have no side effects
2. Test with various host apps
3. Verify test isolation

## Parent/Sub Tasks
- Parent Task: Code smell remediation initiative
- Related: Library best practices

## Cross-Task Validation
- Interfaces: New configure_logging() API
- Integration: CLI and API need updates
- Breaking changes: Apps relying on auto-config
- Migration: Document configuration steps

## Code References
- `src/core/logging.py` - Remove global config
- All files using `logging.getLogger()`
- CLI and API entry points
- Test setup files

## Migration Guide

### For Applications
```python
# Before: Logging was auto-configured (bad)
import praxis
# Logging already changed!

# After: Explicit configuration (good)
import praxis
from praxis.core.logger_utils import configure_logging

# Configure only when you want
configure_logging(level="DEBUG", format="%(asctime)s - %(name)s - %(message)s")
```

### For Tests
```python
# In conftest.py
@pytest.fixture(autouse=True)
def configure_test_logging():
    """Ensure clean logging for tests."""
    # Configure or disable as needed
    logging.getLogger("praxis").setLevel(logging.WARNING)
```

### Default Behavior
- No configuration: Praxis logs follow root logger
- With configuration: Only Praxis logs affected
- Clean integration with host applications

## Benefits
- Follows Python library best practices
- No surprising side effects
- Better test isolation
- Cleaner integration
- User control maintained