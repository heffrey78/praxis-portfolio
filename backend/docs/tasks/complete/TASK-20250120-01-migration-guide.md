# Migration Guide: Event Loop Management Fix

## Overview

This document describes the breaking changes introduced by TASK-20250120-01 which fixes event loop management issues in the plugin execution system.

## Breaking Changes

### 1. PluginExecutor Initialization

The PluginExecutor no longer initializes plugins synchronously in the constructor. Plugins are now initialized lazily on first use.

**Before:**
```python
executor = PluginExecutor()
# Plugins were immediately available in executor.plugins
```

**After:**
```python
executor = PluginExecutor()
# Plugins are not initialized yet
# They will be initialized on first call to execute_plugin() or get_plugin_info_async()
```

### 2. Direct Access to executor.plugins

Direct access to `executor.plugins` before initialization will return an empty dictionary.

**Before:**
```python
executor = PluginExecutor()
print(executor.plugins)  # Shows all discovered plugins
```

**After:**
```python
executor = PluginExecutor()
print(executor.plugins)  # Shows {} until initialized

# To ensure plugins are loaded:
await executor._ensure_plugins_initialized()
print(executor.plugins)  # Now shows all plugins
```

### 3. Plugin Discovery in Async Contexts

Plugin discovery now works correctly in both sync and async contexts, including when called from within FastAPI/uvicorn.

**Before:**
- Plugin discovery was skipped when running inside an active event loop
- This caused silent failures in FastAPI applications

**After:**
- Plugin discovery works consistently in all contexts
- No more silent failures or skipped operations

## Migration Steps

### For Direct API Users

If you're using PluginExecutor directly in your code:

1. **Async Context**: Use the async methods directly
   ```python
   executor = PluginExecutor()
   result = await executor.execute_plugin("plugin_name", params, artifacts_dir)
   ```

2. **Sync Context**: Continue using the sync wrappers
   ```python
   executor = PluginExecutor()
   result = asyncio.run(executor.execute_plugin("plugin_name", params, artifacts_dir))
   ```

### For CLI Users

No changes required. The CLI commands continue to work as before.

### For FastAPI/Server Integrations

The fix ensures plugins work correctly in server contexts:

```python
@app.post("/execute-plugin")
async def execute_plugin(plugin_name: str, params: dict):
    executor = PluginExecutor()
    # This now works correctly even though we're in an async context
    result = await executor.execute_plugin(plugin_name, params, "/tmp/artifacts")
    return result
```

## Benefits

1. **Consistent Behavior**: Plugin execution behaves identically in CLI and server contexts
2. **No Silent Failures**: Plugin discovery is never skipped
3. **Better Performance**: Lazy initialization reduces startup time
4. **Cleaner Code**: No manual event loop detection or creation
5. **Future-Proof**: Follows Python async best practices

## Troubleshooting

### Issue: Plugins Not Found

If you encounter "Plugin not found" errors after the update:

1. Ensure you're not accessing `executor.plugins` before plugin execution
2. If you need early access to plugin list, call `await executor._ensure_plugins_initialized()`

### Issue: Event Loop Errors

If you see event loop related errors:

1. Ensure you're using `await` with async methods
2. Don't mix sync and async calls in the same context
3. Use `asyncio.run()` only at the top level of sync code

## Technical Details

The main changes include:

1. Removed `_sync_initialize_plugin_manager()` method
2. Added `_ensure_plugins_initialized()` async method
3. Modified `execute_plugin()` to call `_ensure_plugins_initialized()`
4. Updated `get_plugin_info_async()` to ensure initialization
5. CLI commands continue to use `asyncio.run()` for compatibility

These changes ensure proper async/await usage throughout the plugin system while maintaining backward compatibility for CLI users.