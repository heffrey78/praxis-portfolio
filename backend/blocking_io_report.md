# Blocking I/O Operations in Async Functions Report

This report identifies synchronous I/O operations within async functions that could block the event loop in the Praxis backend codebase.

## Summary

Found several instances where async functions are using synchronous I/O operations that can block the event loop. These operations should be replaced with their async equivalents or run in a thread pool executor.

## Critical Findings

### 1. **src/core/artifact_manager.py**

- **Line 53**: `task_dir.mkdir(parents=True, exist_ok=True)` - Synchronous mkdir in `get_task_dir()`
- **Note**: Good async implementation exists in `get_task_dir_async()` and `_async_makedirs()` methods
- **Recommendation**: Use the async versions consistently

### 2. **src/core/plugin_executor.py**

- **Line 316**: `artifacts_dir_path.mkdir(parents=True, exist_ok=True)` in `_create_context()`
- **Line 347-348**: Synchronous file reading with `Path(file_path).open()` in `_load_file_content()`
- **Lines 419-420**: `json.loads(value)` - While not I/O, JSON parsing can be CPU-intensive for large payloads
- **Recommendation**: Use `aiofiles` for async file operations or run in executor

### 3. **src/services/history/file_history.py**

Multiple blocking operations in async methods:
- **Line 24**: `self.base_path.mkdir(parents=True, exist_ok=True)` in `__init__`
- **Line 36**: `file_path.exists()` in `async def load_history()`
- **Lines 41-42**: Synchronous file reading with `file_path.open("r")`
- **Lines 72-73**: Synchronous file writing with `file_path.open("w")`
- **Line 81**: `file_path.exists()` in `async def clear_history()`
- **Line 82**: `file_path.unlink()` in `async def clear_history()`
- **Line 87**: `self.base_path.glob("*_history.json")` in `async def list_sessions()`

### 4. **src/plugins/source/web_scrape/plugin.py**

- **Line 98**: `output_dir.mkdir(parents=True, exist_ok=True)` in `async def run()`
- **Lines 123-124**: `json.dumps()` for potentially large metadata

### 5. **src/plugins/transform/content_summarize/utils.py**

- **Line 32**: `json.dumps()` in `async def save_artifacts()` - Can be blocking for large summaries

### 6. **src/api/pipeline.py**

Multiple instances in async route handlers:
- **Lines 512-540**: Several `Path.exists()`, `Path.glob()`, and `file.stat()` calls in `get_pipeline_results()`
- **Lines 579-601**: `task_dir.exists()`, `file_path.exists()`, `file_path.is_file()`, `file_path.stat()` in `get_pipeline_artifact()`

### 7. **src/core/dependency_container.py**

- **Line 271**: `pipelines_dir.exists()` in `async def _load_pipeline_definitions_async()`

### 8. **src/core/task_manager.py**

While not async, this file has heavy file I/O that could benefit from async:
- Multiple synchronous file operations with locks
- Could cause issues if called from async contexts

## Recommendations

### Immediate Actions

1. **Use asyncio.run_in_executor() for blocking operations**:
   ```python
   # Instead of:
   path.mkdir(parents=True, exist_ok=True)
   
   # Use:
   loop = asyncio.get_running_loop()
   await loop.run_in_executor(None, path.mkdir, True, True)
   ```

2. **Use aiofiles for file operations**:
   ```python
   # Instead of:
   with open(file_path, 'r') as f:
       content = f.read()
   
   # Use:
   import aiofiles
   async with aiofiles.open(file_path, 'r') as f:
       content = await f.read()
   ```

3. **For JSON operations with large data**:
   ```python
   # Instead of:
   json_str = json.dumps(large_data)
   
   # Use:
   loop = asyncio.get_running_loop()
   json_str = await loop.run_in_executor(None, json.dumps, large_data)
   ```

### Long-term Improvements

1. **Create async utility functions** for common operations:
   - `async_path_exists()`
   - `async_mkdir()`
   - `async_json_dumps()`
   - `async_json_loads()`

2. **Use the existing async methods** in ArtifactManager as a pattern:
   - `_async_path_exists()`
   - `_async_makedirs()`
   - `get_task_dir_async()`

3. **Consider using aiopath** library for async Path operations

4. **Audit all async functions** to ensure they don't call synchronous I/O operations

## Priority

High priority files to fix:
1. `src/services/history/file_history.py` - All async methods use blocking I/O
2. `src/api/pipeline.py` - API endpoints are performance-critical
3. `src/core/plugin_executor.py` - Core execution path

Medium priority:
1. `src/plugins/source/web_scrape/plugin.py`
2. `src/core/dependency_container.py`

The artifact_manager.py already has good async implementations that can be used as a reference pattern for fixing other files.