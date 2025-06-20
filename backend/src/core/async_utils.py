"""Async utilities for non-blocking I/O operations.

This module provides async wrappers for common blocking operations to prevent
event loop blocking in async contexts.
"""

import asyncio
import json
from functools import partial
from pathlib import Path
from typing import Any, List, Optional, Union


class AsyncFileOps:
    """Async file operations that don't block the event loop."""

    @staticmethod
    async def exists(path: Union[str, Path]) -> bool:
        """Check if path exists without blocking.

        Args:
            path: Path to check

        Returns:
            True if path exists, False otherwise
        """
        path = Path(path)
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, path.exists)

    @staticmethod
    async def is_file(path: Union[str, Path]) -> bool:
        """Check if path is a file without blocking.

        Args:
            path: Path to check

        Returns:
            True if path is a file, False otherwise
        """
        path = Path(path)
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, path.is_file)

    @staticmethod
    async def is_dir(path: Union[str, Path]) -> bool:
        """Check if path is a directory without blocking.

        Args:
            path: Path to check

        Returns:
            True if path is a directory, False otherwise
        """
        path = Path(path)
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, path.is_dir)

    @staticmethod
    async def mkdir(
        path: Union[str, Path], parents: bool = True, exist_ok: bool = True
    ) -> None:
        """Create directory without blocking.

        Args:
            path: Directory path to create
            parents: Create parent directories if needed
            exist_ok: Don't raise error if directory exists
        """
        path = Path(path)
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(
            None, partial(path.mkdir, parents=parents, exist_ok=exist_ok)
        )

    @staticmethod
    async def read_text(path: Union[str, Path], encoding: str = "utf-8") -> str:
        """Read text file without blocking.

        Args:
            path: File path to read
            encoding: Text encoding

        Returns:
            File contents as string
        """
        path = Path(path)
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None, partial(path.read_text, encoding=encoding)
        )

    @staticmethod
    async def write_text(
        path: Union[str, Path], content: str, encoding: str = "utf-8"
    ) -> None:
        """Write text file without blocking.

        Args:
            path: File path to write
            content: Content to write
            encoding: Text encoding
        """
        path = Path(path)
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(
            None, partial(path.write_text, content, encoding=encoding)
        )

    @staticmethod
    async def read_bytes(path: Union[str, Path]) -> bytes:
        """Read binary file without blocking.

        Args:
            path: File path to read

        Returns:
            File contents as bytes
        """
        path = Path(path)
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, path.read_bytes)

    @staticmethod
    async def write_bytes(path: Union[str, Path], content: bytes) -> None:
        """Write binary file without blocking.

        Args:
            path: File path to write
            content: Binary content to write
        """
        path = Path(path)
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, path.write_bytes, content)

    @staticmethod
    async def unlink(path: Union[str, Path], missing_ok: bool = True) -> None:
        """Delete file without blocking.

        Args:
            path: File path to delete
            missing_ok: Don't raise error if file doesn't exist
        """
        path = Path(path)
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, partial(path.unlink, missing_ok=missing_ok))

    @staticmethod
    async def glob(pattern: Union[str, Path], recursive: bool = False) -> List[Path]:
        """Find files matching pattern without blocking.

        Args:
            pattern: Glob pattern
            recursive: Use recursive glob (with **)

        Returns:
            List of matching paths
        """
        path = Path(pattern)
        loop = asyncio.get_running_loop()

        if recursive:
            glob_func = path.parent.rglob
            pattern_str = path.name
        else:
            glob_func = path.parent.glob
            pattern_str = path.name

        result = await loop.run_in_executor(None, glob_func, pattern_str)
        return list(result)

    @staticmethod
    async def stat(path: Union[str, Path]) -> Any:
        """Get file stats without blocking.

        Args:
            path: Path to stat

        Returns:
            File stat object
        """
        path = Path(path)
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, path.stat)


class AsyncJsonOps:
    """Async JSON operations for large payloads."""

    @staticmethod
    async def dumps(
        obj: Any,
        indent: Optional[int] = None,
        ensure_ascii: bool = True,
        sort_keys: bool = False,
        **kwargs: Any,
    ) -> str:
        """Serialize object to JSON without blocking.

        Use this for large objects that might block the event loop.

        Args:
            obj: Object to serialize
            indent: Indentation level
            ensure_ascii: Ensure ASCII output
            sort_keys: Sort dictionary keys
            **kwargs: Additional arguments for json.dumps

        Returns:
            JSON string
        """
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None,
            partial(
                json.dumps,
                obj,
                indent=indent,
                ensure_ascii=ensure_ascii,
                sort_keys=sort_keys,
                **kwargs,
            ),
        )

    @staticmethod
    async def loads(json_str: str, **kwargs: Any) -> Any:
        """Parse JSON string without blocking.

        Use this for large JSON strings that might block the event loop.

        Args:
            json_str: JSON string to parse
            **kwargs: Additional arguments for json.loads

        Returns:
            Parsed object
        """
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, partial(json.loads, json_str, **kwargs))

    @staticmethod
    async def dump_to_file(
        obj: Any,
        path: Union[str, Path],
        indent: Optional[int] = None,
        ensure_ascii: bool = True,
        sort_keys: bool = False,
        **kwargs: Any,
    ) -> None:
        """Serialize object to JSON file without blocking.

        Args:
            obj: Object to serialize
            path: File path to write
            indent: Indentation level
            ensure_ascii: Ensure ASCII output
            sort_keys: Sort dictionary keys
            **kwargs: Additional arguments for json.dumps
        """
        json_str = await AsyncJsonOps.dumps(
            obj, indent=indent, ensure_ascii=ensure_ascii, sort_keys=sort_keys, **kwargs
        )
        await AsyncFileOps.write_text(path, json_str)

    @staticmethod
    async def load_from_file(path: Union[str, Path], **kwargs: Any) -> Any:
        """Load JSON from file without blocking.

        Args:
            path: File path to read
            **kwargs: Additional arguments for json.loads

        Returns:
            Parsed object
        """
        json_str = await AsyncFileOps.read_text(path)
        return await AsyncJsonOps.loads(json_str, **kwargs)


# Convenience functions for common operations
async def async_path_exists(path: Union[str, Path]) -> bool:
    """Check if path exists without blocking."""
    return await AsyncFileOps.exists(path)


async def async_mkdir(
    path: Union[str, Path], parents: bool = True, exist_ok: bool = True
) -> None:
    """Create directory without blocking."""
    await AsyncFileOps.mkdir(path, parents=parents, exist_ok=exist_ok)


async def async_json_dumps(obj: Any, **kwargs: Any) -> str:
    """Serialize object to JSON without blocking."""
    return await AsyncJsonOps.dumps(obj, **kwargs)


async def async_json_loads(json_str: str, **kwargs: Any) -> Any:
    """Parse JSON string without blocking."""
    return await AsyncJsonOps.loads(json_str, **kwargs)
