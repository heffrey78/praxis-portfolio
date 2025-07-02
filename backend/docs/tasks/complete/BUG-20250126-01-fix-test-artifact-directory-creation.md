# BUG-20250126-01 - Fix Test Artifact Directory Creation
Status: COMPLETE
Priority: HIGH
Assignee: Claude Code
Created: 2025-01-26
Updated: 2025-07-02

## Bug Description
Tests are creating a `MagicMock/` directory in the project root instead of using proper temporary directories. This happens when mocked ArtifactManager objects have their `artifacts_dir` property returning a string containing "MagicMock", and the CheckpointManager creates actual files in this path.

## Current Behavior
- Tests create `MagicMock/mock.artifacts_dir/` in the project root
- Real checkpoint files are written to this directory
- Directory persists after tests complete
- Directory was accidentally committed to git

## Expected Behavior
- All test artifacts should be created in pytest's `tmp_path`
- No files should be created in the project directory
- Test cleanup should remove all temporary files

## Root Cause
In `tests/unit/test_checkpoint_manager.py` and other test files:
```python
manager = MagicMock(spec=ArtifactManager)
manager.artifacts_dir = str(artifacts_dir)  # This returns a MagicMock string representation
```

When CheckpointManager uses this path, it creates directories based on the mock's string representation.

## Reproduction Steps
1. Run `pdm run pytest tests/unit/test_checkpoint_manager.py`
2. Check project root for `MagicMock/` directory
3. Directory contains real checkpoint files

## Fix Implementation

### Update Test Fixtures
```python
@pytest.fixture()
def artifact_manager(tmp_path: Path) -> ArtifactManager:
    """Create properly mocked artifact manager."""
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    
    # Create a real mock that returns proper paths
    manager = Mock(spec=ArtifactManager)
    manager.artifacts_dir = str(artifacts_dir)
    
    # Ensure get_artifacts_dir returns real paths
    def get_artifacts_dir(task_id: str) -> str:
        task_dir = artifacts_dir / task_id
        task_dir.mkdir(parents=True, exist_ok=True)
        return str(task_dir)
    
    manager.get_artifacts_dir = Mock(side_effect=get_artifacts_dir)
    
    # Mock async methods properly
    async def mock_path_exists(path: str) -> bool:
        return Path(path).exists()
    
    async def mock_makedirs(path: str, exist_ok: bool = True) -> None:
        Path(path).mkdir(parents=True, exist_ok=exist_ok)
    
    manager.path_exists = Mock(side_effect=mock_path_exists)
    manager.makedirs = Mock(side_effect=mock_makedirs)
    
    return manager
```

## Files to Update
1. `tests/unit/test_checkpoint_manager.py`
2. `tests/integration/test_checkpoint_persistence.py`
3. Any other test file that mocks ArtifactManager

## Testing & Validation
- Run all affected tests
- Verify no `MagicMock/` directory is created
- Ensure tests still pass
- Check `tmp_path` contains test artifacts
- Verify cleanup after test run

## Acceptance Criteria
- No `MagicMock/` directory created during tests
- All test artifacts use `tmp_path`
- Tests continue to pass
- No hardcoded paths in tests
- Proper cleanup of temporary files

## Parent/Sub Tasks
- Parent Task: None
- Sub Tasks: None
- Dependencies: None

## Definition of Done
- [x] Test fixtures updated to use tmp_path properly
- [x] No MagicMock directory created during test runs
- [x] All tests passing
- [x] MagicMock directory removed from repository
- [x] .gitignore updated to prevent future commits
- [x] Code reviewed

## Implementation Summary
- Created shared `mock_artifact_manager` fixture in `tests/conftest.py`
- Updated all test files using MagicMock for ArtifactManager to use the new fixture
- Used `Mock` instead of `MagicMock` to avoid string representation issues
- Ensured all paths use pytest's temporary directories
- No MagicMock directory found in project root (already clean)
- MagicMock/ already present in .gitignore