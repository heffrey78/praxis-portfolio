"""
Artifact Manager Tests

Tests for the ArtifactManager class which handles saving, loading, and managing artifacts.
The tests follow the Arrange-Act-Assert pattern with Given/When/Then style comments.
"""

import asyncio
import contextlib
import logging

import pytest

from src.core.artifact_manager import ArtifactManager
from src.core.artifacts import ArtifactCommand, CommandStatus

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@pytest.fixture()
def test_artifacts_dir(tmp_path):
    """
    Create an isolated temporary directory for artifacts during tests.

    This fixture ensures each test has its own clean directory.
    """
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    logger.info(f"Created test artifacts directory: {artifacts_dir}")
    return artifacts_dir
    # No need to clean up as pytest will remove tmp_path


@pytest.fixture()
def artifact_manager(test_artifacts_dir):
    """
    Create an ArtifactManager instance with a dedicated test directory.

    This ensures test isolation and prevents interference with other tests.
    """
    manager = ArtifactManager(test_artifacts_dir)
    logger.info(f"Created artifact manager with base dir: {test_artifacts_dir}")
    return manager


class TestArtifactManagerBasicOperations:
    """
    Feature: Basic Artifact Storage and Retrieval
      As a developer
      I want to store and retrieve different types of artifacts
      So that pipeline outputs can be saved and accessed reliably
    """

    @pytest.mark.asyncio()
    async def test_save_and_read_text_artifact(self, artifact_manager):
        """
        Scenario: Save and read a text artifact
          Given an initialized ArtifactManager
          When I save a text artifact
          Then the command should complete successfully
          And the content should be retrievable without changes
        """
        # --- AAA: Arrange, Act, Assert ---

        # Given: Prepare test data
        task_id = "task1"
        filename = "test.txt"
        content = "Hello, World!"

        # When: Save the artifact
        result = await artifact_manager.save_artifact(task_id, filename, content)

        # Then: Verify command completed successfully
        assert isinstance(
            result, ArtifactCommand
        ), "Result should be an ArtifactCommand"
        assert (
            result.status == CommandStatus.COMPLETED
        ), f"Command should be completed, got {result.status}"

        # And: File should exist
        artifact_path = artifact_manager.get_artifact_path(task_id, filename)
        assert artifact_path.exists(), f"Artifact file should exist at {artifact_path}"

        # And: Read back the content
        read_content = artifact_manager.read_artifact(task_id, filename)
        assert read_content == content, "Retrieved content should match the original"

    @pytest.mark.asyncio()
    async def test_save_and_read_json_artifact(self, artifact_manager):
        """
        Scenario: Save and read a JSON artifact
          Given an initialized ArtifactManager
          When I save a JSON artifact
          Then the command should complete successfully
          And the content should be retrievable as the original data structure
        """
        # --- AAA: Arrange, Act, Assert ---

        # Given: Prepare JSON test data
        task_id = "task1"
        filename = "test.json"
        content = {"key": "value", "list": [1, 2, 3], "nested": {"a": "b"}}

        # When: Save the artifact
        result = await artifact_manager.save_artifact(task_id, filename, content)

        # Then: Verify command completed successfully
        assert (
            result.status == CommandStatus.COMPLETED
        ), f"Command should be completed, got {result.status}"

        # And: File should exist
        artifact_path = artifact_manager.get_artifact_path(task_id, filename)
        assert artifact_path.exists(), f"Artifact file should exist at {artifact_path}"

        # And: Read and verify content
        read_content = artifact_manager.read_artifact(task_id, filename)
        assert (
            read_content == content
        ), "Retrieved JSON should match the original structure"

    @pytest.mark.asyncio()
    async def test_save_and_read_binary_artifact(self, artifact_manager):
        """
        Scenario: Save and read a binary artifact
          Given an initialized ArtifactManager
          When I save a binary artifact
          Then the command should complete successfully
          And the binary content should be retrievable without changes
        """
        # --- AAA: Arrange, Act, Assert ---

        # Given: Prepare binary test data
        task_id = "task1"
        filename = "test.bin"
        content = b"Binary content \x00\x01\x02\x03"

        # When: Save the artifact
        result = await artifact_manager.save_artifact(task_id, filename, content)

        # Then: Verify command completed successfully
        assert (
            result.status == CommandStatus.COMPLETED
        ), f"Command should be completed, got {result.status}"

        # And: File should exist
        artifact_path = artifact_manager.get_artifact_path(task_id, filename)
        assert artifact_path.exists(), f"Artifact file should exist at {artifact_path}"

        # And: Read and verify binary content
        read_content = artifact_manager.read_artifact(task_id, filename)
        assert (
            read_content == content
        ), "Retrieved binary data should match the original"


class TestArtifactManagerUtilityOperations:
    """
    Feature: Artifact Management Utilities
      As a developer
      I want to check existence and get paths for artifacts
      So that I can efficiently work with stored artifacts
    """

    @pytest.mark.asyncio()
    async def test_artifact_exists(self, artifact_manager):
        """
        Scenario: Check if an artifact exists
          Given an initialized ArtifactManager
          When I save an artifact
          Then artifact_exists should return true for that artifact
          And artifact_exists should return false for nonexistent artifacts
        """
        # --- AAA: Arrange, Act, Assert ---

        # Given: Task ID and filenames
        task_id = "task1"
        filename = "test.txt"
        nonexistent = "nonexistent.txt"

        # When: Save an artifact
        await artifact_manager.save_artifact(task_id, filename, "content")

        # Then: Check existence
        assert artifact_manager.artifact_exists(
            task_id, filename
        ), f"The artifact {filename} should exist"
        assert not artifact_manager.artifact_exists(
            task_id, nonexistent
        ), f"The artifact {nonexistent} should not exist"

    @pytest.mark.asyncio()
    async def test_get_artifact_path(self, artifact_manager):
        """
        Scenario: Get the path to an artifact
          Given an initialized ArtifactManager
          When I save an artifact
          Then get_artifact_path should return the correct path
        """
        # --- AAA: Arrange, Act, Assert ---

        # Given: Task ID and filename
        task_id = "task1"
        filename = "test.txt"

        # When: Save an artifact
        await artifact_manager.save_artifact(task_id, filename, "content")

        # Then: Get path and verify it exists and has the correct structure
        path = artifact_manager.get_artifact_path(task_id, filename)
        assert path.exists(), f"The path {path} should exist"
        assert path.name == filename, f"The filename should be {filename}"
        assert task_id in str(path), f"The path should contain the task_id {task_id}"

    @pytest.mark.asyncio()
    async def test_save_artifact_with_subdir(self, artifact_manager):
        """
        Scenario: Save an artifact in a subdirectory
          Given an initialized ArtifactManager
          When I save an artifact with a subdirectory
          Then the file should exist in that subdirectory
          And the content should be retrievable using the subdirectory parameter
        """
        # --- AAA: Arrange, Act, Assert ---

        # Given: Task ID, filename, and subdirectory
        task_id = "task1"
        filename = "test.txt"
        subdir = "subdir"
        content = "Content in subdirectory"

        try:
            # When: Save the artifact with a subdirectory
            result = await artifact_manager.save_artifact(
                task_id, filename, content, subdir=subdir
            )

            # Then: Verify command completed successfully
            assert (
                result.status == CommandStatus.COMPLETED
            ), f"Command should be completed, got {result.status}"

            # And: File should exist in subdirectory
            artifact_path = artifact_manager.get_artifact_path(
                task_id, filename, subdir=subdir
            )
            assert (
                artifact_path.exists()
            ), f"Artifact file should exist at {artifact_path}"
            assert subdir in str(
                artifact_path
            ), f"Path should include subdirectory '{subdir}'"

            # And: Read and verify content using subdirectory
            read_content = artifact_manager.read_artifact(
                task_id, filename, subdir=subdir
            )
            assert (
                read_content == content
            ), "Retrieved content should match the original"
        finally:
            # Ensure all async resources are properly cleaned up
            pending = asyncio.all_tasks()
            for task in pending:
                if not task.done() and task != asyncio.current_task():
                    task.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await task


class TestArtifactManagerErrorHandling:
    """
    Feature: Artifact Error Handling
      As a developer
      I want proper error handling for artifact operations
      So that issues are clearly identified and reported
    """

    @pytest.mark.asyncio()
    async def test_unsupported_content_type(self, artifact_manager):
        """
        Scenario: Attempt to save an unsupported content type
          Given an initialized ArtifactManager
          When I try to save an object with unsupported type
          Then a RuntimeError should be raised with a descriptive message
        """
        # --- AAA: Arrange, Act, Assert ---

        # Given: Task ID and filename
        task_id = "task1"
        filename = "test.txt"

        # When/Then: Try to save an unsupported type and expect an error
        with pytest.raises(RuntimeError) as exc_info:
            await artifact_manager.save_artifact(task_id, filename, object())

        # Verify error message
        assert "Unsupported content type" in str(
            exc_info.value
        ), "Error should mention 'Unsupported content type'"

    def test_read_nonexistent_artifact(self, artifact_manager):
        """
        Scenario: Attempt to read a nonexistent artifact
          Given an initialized ArtifactManager
          When I try to read a file that doesn't exist
          Then a FileNotFoundError should be raised with a descriptive message
        """
        # --- AAA: Arrange, Act, Assert ---

        # Given: Task ID and nonexistent filename
        task_id = "task1"
        filename = "nonexistent.txt"

        # When/Then: Try to read a nonexistent file and expect an error
        with pytest.raises(FileNotFoundError) as exc_info:
            artifact_manager.read_artifact(task_id, filename)

        # Verify error message
        assert "Artifact not found" in str(
            exc_info.value
        ), "Error should mention 'Artifact not found'"
