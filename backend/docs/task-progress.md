# Task Progress

## Fix Conversation History Content Extraction

### Summary

Fixed an issue where the conversation history was storing assistant responses with metadata structure (`{annotations: [], text: "...", type: "output_text"}`) causing the OpenAI converter to fail on subsequent requests.

### Changes Made

1. **Updated src/services/conversation_runner.py**: Enhanced `extract_content_from_response_item` function
   - Added logic to detect and extract text from structured content with `type: "output_text"`
   - Handles both single dict and list of dict content formats
   - Extracts plain text from metadata structures before saving to history
   - Maintains compatibility with existing plain string and OpenAI formats

### Technical Details

The issue occurred because:
- Assistant responses were stored with metadata in conversation history
- The OpenAI chat completions converter couldn't handle this custom format
- This caused a `UserError: Unknown content` when processing the second request

The fix properly extracts plain text from various content structures:
- Single dict with `type: "output_text"` → extracts `text` field
- List of dicts with structured content → extracts and joins text fields
- Plain strings and other formats → passes through unchanged

### Testing Status

- ✅ Ruff linting passed
- ✅ Ruff formatting applied
- ✅ Mypy type checking passed

---

## MCP Server External Plugins Support

### Summary

Updated the MCP server to properly return external plugins in addition to internal plugins, matching the behavior of the GraphQL API.

### Changes Made

1. **Updated src/mcp/resources/plugins.py**: Modified plugin resource handlers to use plugin service
   - Changed `list_plugins()` to use `plugin_service.get_all_plugin_info()` instead of directly accessing `step_registry`
   - Changed `get_plugin()` to use `plugin_service.get_plugin_info_by_id()` for consistency
   - Now returns comprehensive plugin metadata including type, config fields, and JSON schemas
   - Matches the GraphQL implementation's approach

### Technical Details

The MCP server was directly accessing the StepRegistry and manually extracting plugin information, which worked for internal plugins but might miss metadata for external plugins. By switching to use the PluginService (same as the GraphQL implementation), the MCP server now:

- Gets both internal and external plugins loaded via the `PRAXIS_PLUGIN_PATHS` environment variable
- Provides complete metadata for all plugins including proper type information and JSON schemas
- Maintains consistency with the GraphQL API responses

### Testing Status

- ✅ Ruff linting passed
- ✅ Ruff formatting applied
- ✅ Mypy type checking passed

---

## Previous Task: Jinja Template Processing in Config Section

### Summary

Successfully implemented Jinja2 template processing for the config section of pipeline steps. This allows pipeline authors to use `{{parameter}}` syntax in step configurations to substitute values from pipeline parameters.

### Changes Made

1. **Created template_processor.py**: A new module that handles Jinja2 template processing
   - Processes strings containing `{{}}` syntax
   - Recursively processes dictionaries and lists
   - Safe handling of undefined variables

2. **Modified dag_executor.py**: Added template processing before plugin instantiation
   - Added `TemplateProcessor` to DAG executor
   - Extract template context from ExecutionContext
   - Process step config through template processor before passing to plugin
   - Fixed attribute name to access `_pipeline_context` instead of `_wrapped_context`

3. **Updated agent plugin**: Modified to support both greeting and user input
   - Added `user_message` field to AgentConfig
   - Implemented `_add_assistant_greeting` method
   - Logic to handle both initial_message (greeting) and user_message

4. **Modified shell_command plugin**: Enhanced environment variable handling
   - Changed `_prepare_environment` to include ALL context data (including pipeline parameters)
   - Previously only added specific fields like "stdout", "stderr", etc.
   - Now adds all simple types (strings, numbers, booleans) from context to environment

### Current Status

✅ **FULLY WORKING** - The implementation is complete and tested. Both issues have been resolved:
1. Jinja2 template processing works correctly in config sections
2. Pipeline parameters are now accessible as environment variables in shell commands

### Example Usage

```yaml
steps:
  - name: requirements_interview
    plugin: agent
    config:
      agent_config_file: "github-issue/agent_config.yaml"
      mode: single_turn
      initial_message: |
        Hi! I'm here to help...
      user_message: "{{initial_context}}"  # This gets substituted with parameter value

  - name: debug_inputs
    plugin: shell_command
    depends_on: [requirements_interview]
    config:
      command: |
        echo "initial_context from params: ${initial_context}"  # Now accessible!
```

When run with: `praxis pipeline run github-issue-task-generator -p "initial_context=I need to paint my house"`

The pipeline will:
1. Substitute `{{initial_context}}` in the agent config with "I need to paint my house"
2. The agent will process this as the user's input
3. The shell command will have access to `initial_context` as an environment variable
4. Output: "initial_context from params: I need to paint my house"

### Testing

- Agent plugin single_turn mode test passes
- Pipeline execution with parameter substitution works correctly
- Shell commands can access pipeline parameters as environment variables