# Task Progress: Understanding Parameter Flow from CLI to Plugins

## Analysis Summary

I've analyzed how parameters flow from the CLI to plugins in the Praxis system. Here's what I found:

## 1. CLI Parameter Handling

### Pipeline Run Command
- Located in `/src/cli/pipeline.py`, the `run_pipeline` command accepts parameters via `-p/--param` options
- Parameters are parsed in `parse_parameters()` function (line 943) which splits `key=value` pairs
- The `@` file syntax is **NOT** handled at the CLI level for pipeline commands

### Plugin Run Command
- Located in `/src/cli/plugin.py`, the `run_plugin` command also accepts `-p/--param` options
- Parameters are parsed similarly as `key=value` pairs
- The `@` file syntax is handled later in the PluginExecutor

## 2. PluginInputResolver Analysis

The `PluginInputResolver` (in `/src/core/plugin_input_resolver.py`) is responsible for:
- Resolving inputs for plugins based on their Pydantic InputModel
- Checking multiple sources for input values:
  1. Step-specific data in context (e.g., `context[step_config.name]`)
  2. Direct fields in context matching InputModel fields
  3. Context extras (for resolved connection inputs)
  4. Fallback to context fields using aliases

Key features:
- Supports models with `extra="allow"` to accept additional fields
- Handles connection inputs (fields starting with `prev_`, `previous_`, `input_`, `source_`)
- Validates inputs using Pydantic models

## 3. Pipeline Context Flow

### Parameter Storage
When a pipeline is executed:
1. CLI parameters are parsed into a dictionary
2. Parameters are added to the execution context (lines 410-413 in pipeline.py):
   ```python
   for key, value in params.items():
       context[key] = value
   ```
3. The context is passed to plugins during execution

### File Parameter Handling
The `@` syntax for file parameters is handled in `PluginExecutor._process_parameters()`:
- If a parameter value starts with `@`, the file path is extracted
- For text-like parameters (`text`, `transcript`, `content`, `file_content`), the file content is loaded
- For other parameters, a Path object is created

## Key Findings for Dialogue/Prompt Parameters

1. **CLI Level**: Parameters must be passed as `-p dialogue=value` or `-p prompt=value`
2. **File Support**: You can use `-p dialogue=@dialogue.txt` to load from a file
3. **Context Access**: Parameters are available in the pipeline context as `context["dialogue"]` or `context["prompt"]`
4. **Plugin Access**: The PluginInputResolver will make these available to plugins if:
   - The plugin's InputModel has a `dialogue` or `prompt` field
   - The model has `extra="allow"` configured

## Recommendations for Implementation

To properly support dialogue and prompt parameters:

1. **No special handling needed** - The existing parameter flow supports these parameters
2. **Plugins should define fields** in their InputModel:
   ```python
   class InputModel(BaseModel):
       dialogue: Optional[str] = None
       prompt: Optional[str] = None
       # ... other fields
   ```
3. **CLI usage examples**:
   ```bash
   # Direct value
   praxis pipeline run my_pipeline -p dialogue="User: Hello\nAssistant: Hi there!"
   
   # From file
   praxis pipeline run my_pipeline -p dialogue=@conversation.txt
   ```

## Current Implementation Status

✅ CLI parameter parsing works correctly
✅ File loading with @ syntax is implemented (but only in PluginExecutor, not pipeline CLI)
✅ PluginInputResolver correctly resolves parameters to plugin inputs
✅ Context properly stores and retrieves parameters

⚠️ Note: The @ file syntax only works when running plugins directly (`praxis plugin run`), not in pipeline runs. For pipelines, users would need to read the file content and pass it as a string parameter.