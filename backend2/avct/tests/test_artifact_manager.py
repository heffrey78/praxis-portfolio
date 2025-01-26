import pytest
import os
import json
import logging
from avct.core.artifact_manager import ArtifactManager

# Configure logging
logging.basicConfig(level=logging.DEBUG)

@pytest.fixture
def artifact_manager(temp_artifacts_dir):
    manager = ArtifactManager(str(temp_artifacts_dir))
    return manager

@pytest.mark.asyncio
async def test_save_and_read_text_artifact(artifact_manager):
    content = "Hello, World!"
    try:
        path = await artifact_manager.save_artifact("task1", "test.txt", content)
        
        # Verify file exists
        assert os.path.exists(path)
        
        # Read back the content
        read_content = artifact_manager.read_artifact("task1", "test.txt")
        assert read_content == content
    except Exception as e:
        logging.error(f"Test failed with error: {e}", exc_info=True)
        raise

@pytest.mark.asyncio
async def test_save_and_read_json_artifact(artifact_manager):
    content = {"key": "value", "list": [1, 2, 3]}
    path = await artifact_manager.save_artifact("task1", "test.json", content)
    
    # Verify file exists
    assert os.path.exists(path)
    
    # Read and verify content
    read_content = artifact_manager.read_artifact("task1", "test.json")
    assert read_content == content

@pytest.mark.asyncio
async def test_save_and_read_binary_artifact(artifact_manager):
    content = b"Binary content"
    path = await artifact_manager.save_artifact("task1", "test.bin", content)
    
    # Verify file exists
    assert os.path.exists(path)
    
    # Read and verify content
    read_content = artifact_manager.read_artifact("task1", "test.bin")
    assert read_content == content

@pytest.mark.asyncio
async def test_artifact_exists(artifact_manager):
    # Save an artifact
    await artifact_manager.save_artifact("task1", "test.txt", "content")
    
    # Check existence
    assert artifact_manager.artifact_exists("task1", "test.txt")
    assert not artifact_manager.artifact_exists("task1", "nonexistent.txt")

@pytest.mark.asyncio
async def test_get_artifact_path(artifact_manager):
    # Save an artifact
    saved_path = await artifact_manager.save_artifact("task1", "test.txt", "content")
    
    # Get path and verify
    path = artifact_manager.get_artifact_path("task1", "test.txt")
    assert path == saved_path

@pytest.mark.asyncio
async def test_save_artifact_with_subdir(artifact_manager):
    content = "Content in subdirectory"
    path = await artifact_manager.save_artifact("task1", "test.txt", content, subdir="subdir")
    
    # Verify file exists in subdirectory
    assert path.exists()
    assert "subdir" in str(path)
    
    # Read and verify content
    read_content = artifact_manager.read_artifact("task1", "test.txt", subdir="subdir")
    assert read_content == content

@pytest.mark.asyncio
async def test_unsupported_content_type(artifact_manager):
    with pytest.raises(ValueError) as exc_info:
        await artifact_manager.save_artifact("task1", "test.txt", object())
    assert "Unsupported content type" in str(exc_info.value)

def test_read_nonexistent_artifact(artifact_manager):
    with pytest.raises(FileNotFoundError) as exc_info:
        artifact_manager.read_artifact("task1", "nonexistent.txt")
    assert "Artifact not found" in str(exc_info.value) 