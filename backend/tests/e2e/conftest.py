import os
import shutil
import tempfile
import uuid
import pytest
from pathlib import Path
from typing import Generator


@pytest.fixture(scope="function")
def temp_dir() -> Generator[Path, None, None]:
    """Create a temporary directory for testing."""
    with tempfile.TemporaryDirectory() as temp_path:
        temp_dir = Path(temp_path)
        yield temp_dir


@pytest.fixture(scope="function")
def artifacts_dir(temp_dir: Path) -> Generator[Path, None, None]:
    """Create a temporary artifacts directory."""
    artifacts_dir = temp_dir / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    
    # Create a task_history.json file
    with open(artifacts_dir / "task_history.json", "w") as f:
        f.write('{"tasks": {}}')
    
    yield artifacts_dir


@pytest.fixture(scope="function")
def task_id() -> str:
    """Generate a unique task ID for testing."""
    return str(uuid.uuid4())


@pytest.fixture(scope="session")
def sample_video_url() -> str:
    """Return a sample YouTube video URL for testing."""
    return "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


@pytest.fixture(scope="session")
def sample_text() -> str:
    """Return a sample text for text analysis testing."""
    return (
        "Artificial intelligence is transforming many industries. "
        "Machine learning models can analyze data and make predictions. "
        "Natural language processing allows computers to understand human language. "
        "Computer vision enables machines to interpret and process visual information."
    ) 