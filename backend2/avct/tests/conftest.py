import pytest
import tempfile
import shutil
import json
from datetime import datetime, UTC
from pathlib import Path
from avct.core.dependency_container import DependencyContainer

@pytest.fixture(autouse=True)
def cleanup_artifacts():
    """Clean up test-created contents in the artifacts directory while preserving existing content."""
    artifacts_dir = Path(__file__).parent.parent.parent / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    
    # Record the current time - we'll only clean up tasks created after this
    test_start_time = datetime.now(UTC).isoformat()
    
    # Load existing task history
    history_file = artifacts_dir / "task_history.json"
    if not history_file.exists():
        history_file.write_text('{"tasks": {}}')
    
    with open(history_file, 'r') as f:
        existing_history = json.load(f)
    
    yield
    
    # After test: Load current history and identify test-created tasks
    with open(history_file, 'r') as f:
        current_history = json.load(f)
    
    # Find tasks created during the test
    test_tasks = {
        task_id for task_id, task in current_history["tasks"].items()
        if task.get("created_at", "") >= test_start_time
    }
    
    # Remove only the test-created task directories
    for task_id in test_tasks:
        task_dir = artifacts_dir / task_id
        if task_dir.exists():
            shutil.rmtree(task_dir)
    
    # Restore task history to include only non-test tasks
    restored_history = {"tasks": {}}
    for task_id, task in current_history["tasks"].items():
        if task_id not in test_tasks:
            restored_history["tasks"][task_id] = task
    
    # Write back the restored history
    with open(history_file, 'w') as f:
        json.dump(restored_history, f, indent=2)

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