import pytest
import tempfile
import shutil
import json
from pathlib import Path
from ..dependency_container import DependencyContainer

@pytest.fixture(autouse=True)
def cleanup_artifacts():
    """Clean up test-created contents in the artifacts directory while preserving the directory structure."""
    artifacts_dir = Path(__file__).parent.parent.parent / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    
    # Create empty task history if it doesn't exist
    history_file = artifacts_dir / "task_history.json"
    if not history_file.exists():
        history_file.write_text('{"tasks": {}}')
        
    yield
    
    # After test: Clean up all subdirectories but preserve artifacts dir and task_history.json
    for item in artifacts_dir.iterdir():
        if item.is_dir():
            shutil.rmtree(item)
        elif item.name != "task_history.json":
            item.unlink()
            
    # Reset task_history.json to empty state
    history_file.write_text('{"tasks": {}}')

@pytest.fixture
def temp_artifacts_dir():
    """Create a temporary directory for test artifacts that is automatically cleaned up."""
    with tempfile.TemporaryDirectory() as temp_dir:
        yield Path(temp_dir)

@pytest.fixture
def dependency_container(temp_artifacts_dir):
    """Create a dependency container with a temporary artifacts directory."""
    container = DependencyContainer({
        'artifacts_dir': str(temp_artifacts_dir)
    })
    yield container 