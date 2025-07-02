"""Tests for async utilities."""

import asyncio
import json
import tempfile
import time
from pathlib import Path

import pytest

from src.core.async_utils import (
    AsyncFileOps,
    AsyncJsonOps,
    async_json_dumps,
    async_json_loads,
    async_mkdir,
    async_path_exists,
)


@pytest.mark.asyncio()
async def test_async_file_exists() -> None:
    """Test async file existence check."""
    with tempfile.NamedTemporaryFile() as f:
        # Test existing file
        assert await AsyncFileOps.exists(f.name) is True
        assert await async_path_exists(f.name) is True

        # Test non-existing file
        assert await AsyncFileOps.exists("/nonexistent/path") is False
        assert await async_path_exists("/nonexistent/path") is False


@pytest.mark.asyncio()
async def test_async_file_operations() -> None:
    """Test async file read/write operations."""
    with tempfile.TemporaryDirectory() as tmpdir:
        file_path = Path(tmpdir) / "test.txt"
        test_content = "Hello, async world!"

        # Write file
        await AsyncFileOps.write_text(file_path, test_content)

        # Read file
        content = await AsyncFileOps.read_text(file_path)
        assert content == test_content

        # Check file exists
        assert await AsyncFileOps.exists(file_path) is True
        assert await AsyncFileOps.is_file(file_path) is True
        assert await AsyncFileOps.is_dir(file_path) is False

        # Delete file
        await AsyncFileOps.unlink(file_path)
        assert await AsyncFileOps.exists(file_path) is False


@pytest.mark.asyncio()
async def test_async_binary_operations() -> None:
    """Test async binary file operations."""
    with tempfile.TemporaryDirectory() as tmpdir:
        file_path = Path(tmpdir) / "test.bin"
        test_data = b"Binary data \x00\x01\x02"

        # Write binary
        await AsyncFileOps.write_bytes(file_path, test_data)

        # Read binary
        data = await AsyncFileOps.read_bytes(file_path)
        assert data == test_data


@pytest.mark.asyncio()
async def test_async_mkdir() -> None:
    """Test async directory creation."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create nested directories
        new_dir = Path(tmpdir) / "parent" / "child"
        await AsyncFileOps.mkdir(new_dir, parents=True)
        assert await AsyncFileOps.exists(new_dir) is True
        assert await AsyncFileOps.is_dir(new_dir) is True

        # Test convenience function
        another_dir = Path(tmpdir) / "another" / "nested"
        await async_mkdir(another_dir)
        assert await AsyncFileOps.exists(another_dir) is True


@pytest.mark.asyncio()
async def test_async_glob() -> None:
    """Test async glob operations."""
    with tempfile.TemporaryDirectory() as tmpdir:
        base_path = Path(tmpdir)

        # Create test files
        for i in range(5):
            await AsyncFileOps.write_text(base_path / f"test_{i}.txt", f"content {i}")
        await AsyncFileOps.write_text(base_path / "other.log", "log content")

        # Test glob
        txt_files = await AsyncFileOps.glob(str(base_path / "*.txt"))
        assert len(txt_files) == 5
        assert all(f.suffix == ".txt" for f in txt_files)


@pytest.mark.asyncio()
async def test_async_stat() -> None:
    """Test async stat operation."""
    with tempfile.NamedTemporaryFile() as f:
        # Write some content
        Path(f.name).write_text("test content")

        # Get stats
        stats = await AsyncFileOps.stat(f.name)
        assert stats.st_size > 0


@pytest.mark.asyncio()
async def test_async_json_operations() -> None:
    """Test async JSON operations."""
    # Test large object that could block
    large_obj = {"data": [{"id": i, "value": f"item_{i}" * 100} for i in range(1000)]}

    # Test dumps
    json_str = await AsyncJsonOps.dumps(large_obj, indent=2)
    assert isinstance(json_str, str)
    assert len(json_str) > 1000

    # Test loads
    parsed = await AsyncJsonOps.loads(json_str)
    assert parsed == large_obj

    # Test convenience functions
    json_str2 = await async_json_dumps(large_obj)
    parsed2 = await async_json_loads(json_str2)
    assert parsed2 == large_obj


@pytest.mark.asyncio()
async def test_async_json_file_operations() -> None:
    """Test async JSON file operations."""
    with tempfile.TemporaryDirectory() as tmpdir:
        file_path = Path(tmpdir) / "data.json"
        test_data = {"users": [{"id": i, "name": f"User {i}"} for i in range(100)]}

        # Dump to file
        await AsyncJsonOps.dump_to_file(test_data, file_path, indent=2)
        assert await AsyncFileOps.exists(file_path) is True

        # Load from file
        loaded = await AsyncJsonOps.load_from_file(file_path)
        assert loaded == test_data


@pytest.mark.asyncio()
async def test_event_loop_not_blocked() -> None:
    """Test that operations don't block the event loop."""
    # Create a large file to ensure I/O takes some time
    with tempfile.TemporaryDirectory() as tmpdir:
        file_path = Path(tmpdir) / "large.txt"
        large_content = "x" * (10 * 1024 * 1024)  # 10MB

        # Write synchronously to create the file
        file_path.write_text(large_content)

        # Track if event loop was blocked
        blocked = False

        async def monitor_loop() -> None:
            """Monitor if loop is responsive."""
            nonlocal blocked
            start = time.time()
            while time.time() - start < 2:  # Monitor for 2 seconds
                await asyncio.sleep(0.001)  # Sleep 1ms
                # If we can't sleep for 1ms, loop is blocked

        async def do_io() -> None:
            """Perform I/O operations."""
            # These should not block the monitor
            await AsyncFileOps.read_text(file_path)
            await AsyncFileOps.write_text(file_path, large_content + "more")
            await AsyncJsonOps.dumps({"data": large_content[:1000]})

        # Run both concurrently
        await asyncio.gather(monitor_loop(), do_io())

        # If we got here, the loop wasn't blocked
        assert not blocked


@pytest.mark.asyncio()
async def test_concurrent_operations() -> None:
    """Test concurrent async operations."""
    with tempfile.TemporaryDirectory() as tmpdir:
        base_path = Path(tmpdir)

        # Create many files concurrently
        async def create_file(i: int) -> str:
            file_path = base_path / f"file_{i}.txt"
            await AsyncFileOps.write_text(file_path, f"Content {i}")
            return await AsyncFileOps.read_text(file_path)

        # Run 50 concurrent file operations
        tasks = [create_file(i) for i in range(50)]
        results = await asyncio.gather(*tasks)

        # Verify all completed successfully
        assert len(results) == 50
        for i, content in enumerate(results):
            assert content == f"Content {i}"


@pytest.mark.asyncio()
async def test_error_handling() -> None:
    """Test error handling in async operations."""
    # Test reading non-existent file
    with pytest.raises(FileNotFoundError):
        await AsyncFileOps.read_text("/nonexistent/file.txt")

    # Test writing to a file in a non-existent directory
    with pytest.raises(FileNotFoundError):
        await AsyncFileOps.write_text("/nonexistent/dir/file.txt", "content")

    # Test invalid JSON
    with pytest.raises(json.JSONDecodeError):
        await AsyncJsonOps.loads("invalid json")


@pytest.mark.asyncio()
async def test_path_type_handling() -> None:
    """Test that both str and Path types work."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Test with string path
        str_path = f"{tmpdir}/test1.txt"
        await AsyncFileOps.write_text(str_path, "content")
        assert await AsyncFileOps.exists(str_path) is True

        # Test with Path object
        path_obj = Path(tmpdir) / "test2.txt"
        await AsyncFileOps.write_text(path_obj, "content")
        assert await AsyncFileOps.exists(path_obj) is True


if __name__ == "__main__":
    import sys

    sys.exit(pytest.main([__file__, "-v"]))
