# Task Progress

## Completed

### Code Review Feedback Incorporation (LogViewPlugin & Core Improvements)

- **Date:** $(date +%Y-%m-%d)
- **Status:** Implemented

**Description:**
Addressed feedback from a code review focusing on the `LogViewPlugin` and related core system improvements. This involved enhancements to error handling, parameter retrieval, security, and code quality, while also identifying areas for future work.

**Specific Changes Based on Review:**

1.  **Error Handling:**
    *   Created a new centralized error file `src/core/errors.py` defining `PraxisError`, `PluginError`, `PluginExecutionError`, `PluginInputError`, etc.
    *   Updated `LogViewPlugin` to use `src.core.errors.PluginExecutionError` instead of its local definition, promoting consistency.
    *   Modified `PluginBase.validate_requirements` to raise the centralized `PluginInputError` on Pydantic validation failures.

2.  **Parameter Retrieval (`LogViewPlugin.run()`):**
    *   Restored the more robust Pydantic alias-aware parameter retrieval logic using `get_model_fields` and checking `field.alias` or `field.name`.
    *   This ensures that if Pydantic field aliases are used in `LogViewInput`, they are correctly resolved when fetching values from the context.

3.  **Debug Logging:**
    *   Removed the explicit `logger.setLevel(logging.DEBUG)` call from `src/mcp/tools/plugin.py` to prevent unintended verbose logging in production environments.

4.  **Security - File Path Validation (`LogViewPlugin.run()`):**
    *   Added a security check to ensure the `target_file_path` (after resolving `log_directory` and `log_file_name`) remains within the intended `base_log_dir` (currently derived from `Path.cwd()` and the configured `log_directory`).
    *   This mitigates potential path traversal vulnerabilities if `log_directory` were misconfigured, even though `log_file_name` is protected by a `Literal` type.

**Previously Completed (Related to PR under review):**

### New Plugin: `LogViewPlugin`

- **Date:** 2024-07-26
- **Status:** Implemented

**Description:**
Created a new plugin named `LogViewPlugin` located in `src/plugins/utility/log_view/`. This plugin allows users to retrieve the tail content of specified log files.

**Features & Parameters:**

-   **Pydantic Models** (`models.py`):
    -   `LogViewInput`:
        -   `log_file_name: Literal["api.log", "backend.log", "mcp.log"]`: Specifies which log file to read.
        -   `tail_lines: int (default: 200, >0)`: Number of lines to retrieve from the end of the file.
    -   `LogViewOutput`:
        -   `log_content: str`: The actual content retrieved from the log file.
        -   `file_path_accessed: str`: The absolute path of the log file that was accessed.
        -   `lines_returned: int`: The number of lines actually returned (can be less than `tail_lines` if the file is shorter).
        -   `log_file_name: str`: The name of the log file processed.
    -   `LogViewConfig`:
        -   `log_directory: str (default: "logs")`: Specifies the directory where log files are stored, relative to the workspace root.
-   **Plugin Logic** (`plugin.py`):
    -   Inherits from `PluginBase` and uses the defined Pydantic models for input, output, and configuration.
    -   The `run` method orchestrates the file reading process:
        -   Constructs the log file path using `log_directory` from config and `log_file_name` from input.
        -   Uses `asyncio.to_thread` to perform synchronous file I/O (reading the tail of the file) in a separate thread, preventing blocking of the asyncio event loop.
        -   Employs `collections.deque` for efficient reading of the last N lines.
        -   Includes robust error handling for `FileNotFoundError`, `PermissionError`, and other `IOError` exceptions, logging errors and raising `PluginExecutionError` with user-friendly messages.
-   **Discoverability** (`__init__.py`):
    -   Makes `LogViewPlugin` available for registration and use within the Praxis pipeline system.

**Adherence to Best Practices:**
- The plugin follows the modern architecture guidelines, using Pydantic for clear data contracts.
- Logic is separated (Pydantic models, plugin class, file reading helper).
- Asynchronous operations and error handling are implemented carefully.
- Logging is used for better traceability.

## Task: Simplify MCP Server Startup Command and Add Logging to Dev Scripts

**Completed:**

- Added a new PDM script `mcp-dev` to `pyproject.toml`.
- The `mcp-dev` script runs the MCP server with the following default parameters: `--transport sse --host 127.0.0.1 --port 8081 --mount-path /mcp`.
- Modified the `mcp-dev` script to tee all stdout and stderr to `logs/mcp.log` while also displaying it in the terminal. The script now also ensures the `logs` directory exists before writing the log file.
- This simplifies the local development startup command to `pdm run mcp-dev` and provides logging for the MCP server.
- Modified the `dev` and `dev-debug` PDM scripts in `pyproject.toml` to tee all stdout and stderr to `logs/backend.log` while also displaying output in the terminal. These scripts also now ensure the `logs` directory exists.

## MCP Tool Bugfix - `get_plugins`

**Completed:**

*   **Identified Root Cause:** Diagnosed an `AttributeError` in the `get_plugins` MCP tool (`src/mcp/tools/plugin.py`). The tool was attempting to call a non-existent method `getRegisteredPlugins` on the `StepRegistry` object.
*   **Investigated Working Alternative:** Analyzed the `plugins://list` resource (`src/mcp/resources/plugins.py`), which correctly lists plugins, to understand the proper way to interact with `StepRegistry`.
*   **Implemented Fix:** Modified the `get_plugins` tool to align with the working logic of `plugins://list`:
    *   Retrieved plugin names by iterating over `step_registry._plugin_info.keys()`.
    *   Fetched detailed plugin information for each plugin using `step_registry.get_plugin_class(plugin_id)`.
    -   Enhanced the extraction of `input_types` and `output_types` to better support both modern (Pydantic-based) and legacy plugin structures.
*   **Ensured Consistency:** The fix ensures that the `get_plugins` tool now uses the same mechanism for retrieving plugin data as the functional `plugins://list` resource, resolving the `AttributeError`.

## MCP `get_plugins` Tool Enhancement

**Completed:**

*   **Requirement:** The `get_plugins` MCP tool needed to provide more comprehensive information about plugins, matching the level of detail available through the GraphQL endpoint. This includes plugin `type`, detailed `inputTypes`, `outputTypes` (with name, description, type, and JSON schema), and `configFields` (with name, description, required status, and default values).
*   **Investigation:**
    *   Confirmed that the `PluginService` (`src/services/plugin_service.py`) is responsible for gathering this detailed plugin information via its `get_all_plugin_info()` method, which returns a list of `PluginInfo` dataclasses.
    *   Verified that the GraphQL endpoint (`src/graphql/plugin.py`) uses this `PluginService` by retrieving it from the `DependencyContainer` (`container.get_plugin_service()`).
*   **Implementation:**
    *   Refactored the `get_plugins` tool in `src/mcp/tools/plugin.py`.
    *   Added necessary imports: `PluginService` from `src.services.plugin_service` and `asdict` from `dataclasses`.
    *   Modified the tool to fetch the `PluginService` from the `DependencyContainer`.
    *   Replaced the manual construction of plugin details with a call to `plugin_service.get_all_plugin_info()`.
    *   Used `asdict(plugin_info_object)` to convert each `PluginInfo` dataclass (and its nested dataclasses for type and config field details) into a dictionary suitable for JSON serialization in the tool's response.
*   **Benefits:**
    *   The `get_plugins` MCP tool now returns rich, detailed information for all plugins, consistent with the GraphQL API.
    *   Adheres to the DRY principle by leveraging the existing `PluginService`, centralizing plugin metadata extraction logic.
    *   Improves maintainability by reducing code duplication and relying on a dedicated service for plugin information.

### New MCP Tools: `get_plugin_by_id` and `get_pipeline_by_id`

- **Date:** 2024-07-26
- **Status:** Implemented

**Description:**
Added two new MCP tools to allow fetching details for a single plugin or a single pipeline by their respective IDs, mirroring the functionality and data structure of the GraphQL singular queries.

**Tools Added:**

1.  **`get_plugin_by_id`** (in `src/mcp/tools/plugin.py`):
    *   **Input:** `plugin_id: str`
    *   **Action:** Fetches detailed information for the specified plugin using `PluginService.get_plugin_info_by_id()`.
    *   **Output:** A dictionary representation of the `PluginInfo` dataclass (containing `id`, `name`, `type`, `description`, `version`, `input_types`, `output_types`, `config_fields`), or `None` if the plugin is not found. This ensures parity with the GraphQL `plugin(id:...)` query.

2.  **`get_pipeline_by_id`** (in `src/mcp/tools/pipeline.py`):
    *   **Input:** `pipeline_id: str`
    *   **Action:** Fetches the specific pipeline definition using `PipelineRegistry.get()`.
    *   **Output:** A dictionary representation of the `CorePipelineDefinition` (obtained via its `to_dict()` method, including `id`, `name`, `description`, detailed `params`, and `steps`), or `None` if the pipeline is not found. This ensures parity with the GraphQL `pipeline(id:...)` query.

**Benefits:**
- Provides more granular access to plugin and pipeline data via MCP.
- Avoids the need to fetch all items when details for only one are required.
- Maintains consistency in data structure with the GraphQL API.

- **Identified Bug in MCP Plugin Runner (`TypeError`):** Diagnosed and fixed an `await` misuse on a synchronous method in `src/mcp/tools/plugin.py`.
- **Identified and Fixed CLI Plugin Execution Bug (`AttributeError`):** Corrected `ServiceRegistry.load_config` in `src/core/providers/base.py` to handle string paths.
- **Debugged `LogViewPlugin` Execution (CLI & MCP):**
    - **Context Retrieval:** Simplified parameter fetching in `LogViewPlugin.run` to use direct `context.get()`, resolving initial "missing from context" errors.
    - **Type Conversion:** Added explicit `int()` conversion for `tail_lines` in `LogViewPlugin.run`, fixing a `TypeError`.
    - **Output Correction (`PluginExecutor`):** The `PluginExecutor` in `src/core/plugin_executor.py` was updated to correctly handle Pydantic models returned by modern plugins. It now uses `model_dump()` from the returned model for the final output. This fixed incorrect CLI output for `log_view`.
    - **Output Correction (MCP `run_plugin` tool):** Modified the `run_plugin` tool in `src/mcp/tools/plugin.py` to capture and use the Pydantic model returned by `plugin.run()`. It now uses `model_dump()` for the result, similar to the `PluginExecutor` fix, ensuring correct output in the MCP Inspector.
- **Successful CLI Execution of `LogViewPlugin`:** Verified that `log_view` now runs correctly via the CLI and produces the expected output.

## Next Steps (Post Code Review Incorporation)

*   **Unit Testing (High Priority):**
    *   Write comprehensive unit tests for `LogViewPlugin` (covering success, file not found, permissions, empty files, various `tail_lines`).
    *   Add tests for the new centralized error handling in `src/core/errors.py`.
    *   Ensure test coverage for the path traversal security check in `LogViewPlugin`.
    *   Test Pydantic alias-aware parameter retrieval in `LogViewPlugin`.
    *   Verify `PluginBase.validate_requirements` correctly raises `PluginInputError`.

*   **Documentation Imrovements:**
    *   Improve method and parameter docstrings across newly added/modified code (e.g., `LogViewPlugin`, `src/core/errors.py`, `PluginBase.validate_requirements`) using a consistent style (e.g., Google, reStructuredText).

*   **Core System Enhancements (Longer Term):**
    *   **Centralized Pydantic Validation:** Further investigate and potentially implement a more robust system for Pydantic input model instantiation and validation within `PluginExecutor` (for CLI) and `DAGExecutor` (for pipelines). This validation should ideally occur before `plugin.run()` is called, with the validated Pydantic model instance being made available to the plugin.
    *   **Workspace Root Determination:** Implement a more reliable way to determine the workspace root in `LogViewPlugin` and other relevant places, instead of relying on `Path.cwd()`. This could involve passing it via global configuration or context.

*   **Final Verification:**
    *   Thoroughly test `LogViewPlugin` via CLI and MCP after all changes.
    *   Run the full test suite (`pdm run pytest -v`) to ensure overall stability and no regressions.

## Next Steps

-   Consider adding unit tests for the `LogViewPlugin` to cover various scenarios, including: 
    -   Successful log retrieval.
    -   Log file not found.
    -   Permission issues.
    -   Log file shorter than `tail_lines`.
    -   Different `tail_lines` values.
-   Integrate the plugin into relevant pipelines or provide CLI examples for its usage.

## Task: Simplify MCP Server Startup Command and Add Logging to Dev Scripts

**Completed:**

- Added a new PDM script `mcp-dev` to `pyproject.toml`.
- The `mcp-dev` script runs the MCP server with the following default parameters: `--transport sse --host 127.0.0.1 --port 8081 --mount-path /mcp`.
- Modified the `mcp-dev` script to tee all stdout and stderr to `logs/mcp.log` while also displaying it in the terminal. The script now also ensures the `logs` directory exists before writing the log file.
- This simplifies the local development startup command to `pdm run mcp-dev` and provides logging for the MCP server.
- Modified the `dev` and `dev-debug` PDM scripts in `pyproject.toml` to tee all stdout and stderr to `logs/backend.log` while also displaying output in the terminal. These scripts also now ensure the `logs` directory exists.

**Next:**

- None. Task complete.

## MCP Tool Bugfix - `get_plugins`

**Completed:**

*   **Identified Root Cause:** Diagnosed an `AttributeError` in the `get_plugins` MCP tool (`src/mcp/tools/plugin.py`). The tool was attempting to call a non-existent method `getRegisteredPlugins` on the `StepRegistry` object.
*   **Investigated Working Alternative:** Analyzed the `plugins://list` resource (`src/mcp/resources/plugins.py`), which correctly lists plugins, to understand the proper way to interact with `StepRegistry`.
*   **Implemented Fix:** Modified the `get_plugins` tool to align with the working logic of `plugins://list`:
    *   Retrieved plugin names by iterating over `step_registry._plugin_info.keys()`.
    *   Fetched detailed plugin information for each plugin using `step_registry.get_plugin_class(plugin_id)`.
    -   Enhanced the extraction of `input_types` and `output_types` to better support both modern (Pydantic-based) and legacy plugin structures.
*   **Ensured Consistency:** The fix ensures that the `get_plugins` tool now uses the same mechanism for retrieving plugin data as the functional `plugins://list` resource, resolving the `AttributeError`.

**Next:**

*   Verify the fix by re-testing the `get_plugins` MCP tool.
*   Run full test suite (`pdm run pytest -v`) to ensure no regressions were introduced.

## MCP `get_plugins` Tool Enhancement

**Completed:**

*   **Requirement:** The `get_plugins` MCP tool needed to provide more comprehensive information about plugins, matching the level of detail available through the GraphQL endpoint. This includes plugin `type`, detailed `inputTypes`, `outputTypes` (with name, description, type, and JSON schema), and `configFields` (with name, description, required status, and default values).
*   **Investigation:**
    *   Confirmed that the `PluginService` (`src/services/plugin_service.py`) is responsible for gathering this detailed plugin information via its `get_all_plugin_info()` method, which returns a list of `PluginInfo` dataclasses.
    *   Verified that the GraphQL endpoint (`src/graphql/plugin.py`) uses this `PluginService` by retrieving it from the `DependencyContainer` (`container.get_plugin_service()`).
*   **Implementation:**
    *   Refactored the `get_plugins` tool in `src/mcp/tools/plugin.py`.
    *   Added necessary imports: `PluginService` from `src.services.plugin_service` and `asdict` from `dataclasses`.
    *   Modified the tool to fetch the `PluginService` from the `DependencyContainer`.
    *   Replaced the manual construction of plugin details with a call to `plugin_service.get_all_plugin_info()`.
    *   Used `asdict(plugin_info_object)` to convert each `PluginInfo` dataclass (and its nested dataclasses for type and config field details) into a dictionary suitable for JSON serialization in the tool's response.
*   **Benefits:**
    *   The `get_plugins` MCP tool now returns rich, detailed information for all plugins, consistent with the GraphQL API.
    *   Adheres to the DRY principle by leveraging the existing `PluginService`, centralizing plugin metadata extraction logic.
    *   Improves maintainability by reducing code duplication and relying on a dedicated service for plugin information.

**Next:**

*   Verify the enhanced `get_plugins` MCP tool returns the expected detailed information.
*   Run full test suite (`pdm run pytest -v`) to ensure no regressions were introduced.

### New MCP Tools: `get_plugin_by_id` and `get_pipeline_by_id`

- **Date:** 2024-07-26
- **Status:** Implemented

- **Identified Bug in MCP Plugin Runner (`TypeError`):** Diagnosed and fixed an `await` misuse on a synchronous method in `src/mcp/tools/plugin.py`.
- **Identified and Fixed CLI Plugin Execution Bug (`AttributeError`):** Corrected `ServiceRegistry.load_config` in `src/core/providers/base.py` to handle string paths.
- **Debugged `LogViewPlugin` Execution (CLI & MCP):**
    - **Context Retrieval:** Simplified parameter fetching in `LogViewPlugin.run` to use direct `context.get()`, resolving initial "missing from context" errors.
    - **Type Conversion:** Added explicit `int()` conversion for `tail_lines` in `LogViewPlugin.run`, fixing a `TypeError`.
    - **Output Correction (`PluginExecutor`):** The `PluginExecutor` in `src/core/plugin_executor.py` was updated to correctly handle Pydantic models returned by modern plugins. It now uses `model_dump()` from the returned model for the final output. This fixed incorrect CLI output for `log_view`.
    - **Output Correction (MCP `run_plugin` tool):** Modified the `run_plugin` tool in `src/mcp/tools/plugin.py` to capture and use the Pydantic model returned by `plugin.run()`. It now uses `model_dump()` for the result, similar to the `PluginExecutor` fix, ensuring correct output in the MCP Inspector.
- **Successful CLI Execution of `LogViewPlugin`:** Verified that `log_view` now runs correctly via the CLI and produces the expected output.

## Next Steps

- **Test `LogViewPlugin` with MCP Inspector:** User to re-run the plugin via MCP to confirm the latest fix to the `run_plugin` tool results in correct output (actual log content).
- **Re-evaluate `LogViewPlugin` Parameter Retrieval:** Based on MCP testing, decide whether to restore the more complex (but potentially more robust if fixed) Pydantic alias-checking logic for parameter retrieval in `LogViewPlugin.run` or keep the current simplified direct `context.get()`. The simplified version is currently working well.
- **Consider Centralized Pydantic Validation:** For a long-term improvement, evaluate validating plugin parameters against their `InputModel` earlier in the execution flow (e.g., in `PluginExecutor` or MCP tools).
- **Clean Up Debug Code:** Remove the temporary `logger.setLevel(logging.DEBUG)` and context data log from `src/mcp/tools/plugin.py` after all issues are resolved and verified.
- **Run All Tests:** Execute `pdm run pytest -v` to ensure overall stability and no regressions. 