# Task Progress

## Completed Tasks

- **GraphQL `configFields` Fix (Attempt 1):**
    - Investigated why `configFields` were returning empty in GraphQL queries for plugins.
    - Identified that `PluginService` was not correctly discovering Pydantic config models for plugins due to a mismatch in expected attribute names (`config` vs. `ConfigModel`, `Config`, `config_model_class`).
    - Updated `PluginService._extract_plugin_info` to check for multiple common conventions for defining config models on plugin classes (`Config` inner class, `config_model_class` attribute, `ConfigModel` attribute, and the original `config` attribute).
    - Improved the logic for extracting `default_value`, ensuring it correctly handles cases where no default is specified or the default is `None`, for both Pydantic v1 and v2.
    - Added `inspect` and `pydantic.BaseModel` imports to `src/services/plugin_service.py`.
- **GraphQL `configFields` Fix (Log View Plugin & Pydantic v1 Introspection - Iterative Refinement):**
    - Addressed issues where `configFields` were still incorrect or missing for certain plugins, particularly `log_view` (which uses a Pydantic v1 style config directly on the class).
    - Iteratively refined the Pydantic v1 introspection logic in `PluginService._extract_plugin_info`.
    - **Final Pydantic v1 Introspection Solution:**
        - Determined that for Pydantic v1 `FieldInfo` objects (as encountered from `ModelClass.__fields__.items()`):
            - `field_info_object.annotation` provides the type.
            - `field_info_object.description` provides the description.
            - `field_info_object.default` provides the default value. If this is `PydanticUndefined` (or its type name contains 'Undefined'), the field is required.
        - Updated `_extract_plugin_info` to correctly use these attributes for Pydantic v1 style configurations, leading to accurate `description`, `required`, and `defaultValue` fields in GraphQL.
- **LLM Plugin `model` Configuration & `model_name` Fix:**
    - Added an optional `model: Optional[str]` field to the Pydantic config models (`ContentQAConfig`, `ContentSummarizeConfig`) for `content_qa` and `content_summarize` plugins.
    - Updated the `__init__` methods of these plugins to accept `config.get("model", None)`, ensuring `self.cfg.model` is `None` if not specified in YAML.
    - Modified utility functions (e.g., `generate_qa_for_text`, `_generate_summary`) in `utils.py` for these plugins to pass `model_name=self.cfg.model` to the `plugin.chat()` method.
    - **Fixed Regression:** Updated `PluginBase.chat()` method to:
        - Check for `model_name` in `params`. If present and not `None`, it's popped and used as `model` for the provider call.
        - If `model_name` is `None` or not provided in `params`, the underlying provider (e.g., `OpenAIChatProvider`) will use its configured default model.
        - This resolves the `Unexpected keyword argument 'model_name'` error and ensures correct fallback to default models.
- **MCP Server Initialization Error Fix:**
    - Investigated `RuntimeError: Received request before initialization was complete` occurring in the MCP server.
    - Identified that `PluginService` loads plugin information lazily, which could cause a race condition if MCP requests (e.g., from MCP Inspector) arrive before plugin discovery is complete.
    - Modified `src/mcp/server.py` in the `lifespan` context manager to proactively load all plugin information by calling `plugin_service.get_all_plugin_info()` during server startup. This ensures plugin data is cached and ready before the server accepts requests.
- **CLI Duplicate Progress Message Fix:**
    - Investigated duplicate "RUNNING" status messages in CLI output for pipeline steps.
    - Identified that `DAGExecutor.executeDAG()` was reporting a step as "RUNNING" before creating its execution task, and the task itself (via `_run_with_retries` or similar for loops) would report "RUNNING" again.
    - Removed the initial `self._report_progress(step.name, "running")` call in the main loop of `DAGExecutor.executeDAG()`.
    - The "RUNNING" status is now correctly reported only when the step's actual execution logic is about to begin.
    - This resolves the duplicate CLI progress notices.

## Next Steps

- Thoroughly test the MCP server with the Inspector to ensure the initialization error is resolved and all plugin-related tools function correctly.
- Consider if other services loaded by the `DependencyContainer` might benefit from similar pre-loading during server startup if they exhibit lazy loading patterns and are critical for initial MCP tool interactions.
- Create semantic commits for the `model_name` fix and CLI progress fix, then update this task progress.
- Run all tests to ensure no regressions.

# Task Progress: Webhook Gateway Implementation

## Completed

### 1. Core Webhook Gateway Implementation
- **FastAPI Router:** Created `src/api/webhooks/router.py` with a dynamic router `handle(source: str, request: Request)` to dispatch requests to appropriate adapters.
- **Adapter Base Class:** Developed `src/api/webhooks/base.py` with `WebhookAdapter(ABC)` defining the contract:
    - `parse(self, request: Request) -> Tuple[Dict, Dict]`: To normalize incoming request data into pipeline parameters and metadata.
    - `run_pipeline(self, params: Dict) -> str`: To asynchronously execute the target pipeline (defaulting to `text_analysis`) using `PipelineOrchestrator` and `asyncio.create_task`. Returns a `task_id`.
    - `respond(self, result: Any, extras: Dict) -> None`: For sending a response back to the source system (default is a no-op, designed for fire-and-forget or specific adapter overrides).
- **Adapter Implementations:** Created specific adapters in `src/api/webhooks/`:
    - `slack.py` (`SlackAdapter`): Parses Slack command payload.
    - `github.py` (`GitHubPRAdapter`, `GitHubPRCommentAdapter`): Parses GitHub pull request and issue comment events.
    - `email.py` (`SendGridAdapter`): Parses SendGrid Inbound Parse webhook.
    - `test_echo.py` (`TestEchoAdapter`): A simple adapter for testing, echoes back JSON.
- **Integration with Main App:** Included the webhook router in `src/main.py`.

### 2. Testing
- **Unit Tests:**
    - `tests/webhooks/test_adapters.py`: Contains unit tests for individual adapters using fixture payloads.
    - `tests/webhooks/test_router.py`: Contains tests for the webhook router logic.
- **Test Fixtures:** Added sample payloads in `tests/fixtures/webhooks/` for each adapter:
    - `slack_thread_summary.form`
    - `github_pr_review.json`
    - `github_pr_comment_review.json`
    - `email_ingest.form`
    - `test_echo.json`

### 3. Documentation & Configuration
- **README Update:** Added a comprehensive "Webhook gateway" section to `README.md` (in `backend/README.md`) covering:
    - Local setup with `uvicorn` and `ngrok`.
    - Detailed Slack integration steps (manifest and manual setup), including `.env` requirements for `SLACK_BOT_TOKEN`.
    - Instructions for GitHub and SendGrid (implied by adapter presence, specific documentation can be a follow-up).
- **Slack Manifest:**
    - Created `slack-manifest.example.yaml` as a template for Slack app creation.
    - (Note: A user-specific `slack-manifest.yml` was observed and should be added to `.gitignore`).

### 4. Adherence to Design
- The implementation closely follows the design outlined in the issue, including the directory structure, adapter contract, and router logic.
- Fire-and-forget mechanism for `respond` is implemented in the router, returning `{"queued": True, "task_id": task_id}` immediately.

### 5. Slack Webhook Enhancement: Summarization and Posting Back
- **Created `slack_thread_summary` Pipeline:** Defined `src/pipelines/slack_thread_summary.yaml` which takes a `transcript`, runs the `content_summarize` plugin, and makes the summary available.
- **Updated `SlackAdapter` (`src/api/webhooks/slack.py`):**
    - Changed `pipeline_id` to `"slack_thread_summary"` to use the new dedicated pipeline.
    - Implemented the `respond` method to:
        - Poll `TaskManager.get_task_details(task_id)` for task completion status.
        - Upon successful completion, retrieve the summary artifact using `ArtifactManager.read_artifact(task_id, "summary.txt", subdir="text")` (path confirmed by checking `content_summarize` plugin).
        - Post the retrieved summary text back to the Slack `response_url` using `httpx`.
        - Handle various error conditions (task failure, artifact not found, timeout) by sending appropriate messages back to Slack.
    - Corrected internal method calls (e.g., `get_task_details`, `read_artifact` are not `async`).
    - Added robust error handling for `None` task details.
    - **Added Extensive Debug Logging:** Implemented detailed debug logging in `SlackAdapter.parse` and `SlackAdapter.respond` to trace the flow, log important values (form data, task_id, status, artifact content, Slack API responses), and aid in troubleshooting. This includes logging the `task_id` for correlation and truncating potentially large data in logs.

## Next Steps / Follow-ups (from original issue & new changes)

- **Test Slack Integration End-to-End:** Manually verify that using the `/analyze` command in Slack correctly triggers the `slack_thread_summary` pipeline, posts the summary back to the thread via the `response_url`, and that debug logs provide clear insight into the process.
- **`.gitignore` Update:** Add `slack-manifest.yml` to `.gitignore`.
- **CI Job:** Add CI job `pytest -q tests/webhooks` (if not already covered by existing test jobs).
- **Manual Verification (Original Checklist):**
    - `POST /api/webhooks/slack_thread_summary` with Slack sample returns `{"queued":true,"task_id":...}` within 2s.
    - Pipeline executes and posts back to Slack (covered by new end-to-end test).
- **Confirm Pipeline IDs for Other Adapters:** As per original issue, verify if other adapters (`GitHubPRAdapter`, `SendGridAdapter`, `TestEchoAdapter`) should also have specific pipelines or if `text_analysis` is the intended default if a slug-matching pipeline doesn't exist. The `TestEchoAdapter` might benefit from its own `test_echo` pipeline that simply saves the input as an artifact for test verification.
- **Clarify `SLACK_BOT_TOKEN` Usage:** Confirm with the user that the current `response_url` mechanism for posting back is acceptable for MVP, and that `SLACK_BOT_TOKEN` (though loadable via `.env` and `config.py` if added to `Settings`) is not used for this specific response action but is valuable for future enhancements (e.g., signature verification, other API calls).
- **Future Enhancements (Out of MVP):**
    - Signature verification (Slack signing secret, GitHub HMAC).
    - Redis queue if in-process task management becomes a bottleneck.
    - Structured JSON logs using existing `RotatingFileHandler`.
    - Enable rate-limiting middleware (`slowapi`).

## Potential Issues/Clarifications

- The artifact `summary.txt` is confirmed to be in a `text` subdirectory by the `content_summarize` plugin. The adapter has been updated to reflect this.

## Debugging `SlackAdapter` and `DAGExecutor` for Task Status Updates (May 19 - Continued)

- **Original Problem Recap:** The `SlackAdapter` was timing out because it wasn't seeing the "completed" status for tasks in `task_history.json`. This was traced to `TaskManager.update_step_progress` not being called correctly to update the task's overall status, particularly when pipelines were triggered via the API/webhook path.
- **Root Cause Identified:** The `DAGExecutor._report_progress` method was only attempting to call `task_manager.update_step_progress` if a generic `_progress_callback` was set, which was often `None` in the API/webhook execution path.
- **Initial Fix Attempt:** Modified `DAGExecutor._report_progress` to *always* attempt to call `task_manager.update_step_progress` if its `_container` (DependencyContainer) is available. Extensive logging was added to trace this.
- **New Critical Problem Encountered:** After the above change, `curl` commands to the webhook endpoint (`/api/webhooks/slack_thread_summary`) started hanging, not returning a `task_id` or any response.
- **Diagnosis of Hanging `curl`:**
    - The issue was narrowed down to the Uvicorn server not starting cleanly or hanging very early in the request lifecycle.
    - Restarting the `pdm run dev` server resolved the immediate hanging issue.
- **Verification of `TaskManager` Update Fix:**
    - After a clean server restart, a `curl` command to the webhook endpoint successfully executed and returned a `task_id`.
    - Examination of `artifacts/task_history.json` confirmed that the task's overall status was correctly updated to `"completed"`.
- **Resolution:** The changes made to `DAGExecutor._report_progress` (to always call `task_manager.update_step_progress` when `_container` is available) are now confirmed to be working correctly. The `SlackAdapter` should no longer time out due to incorrect task status.

## Next Steps

- Run all tests (`pdm run pytest -v`) to confirm no regressions from any of the recent changes and ensure all webhook and task management functionalities are stable.

- Monitor server startup and webhook interactions to ensure the previous hanging issues are fully resolved.

## Slack `/analyze` Command Enhancement for Thread and Channel History Summarization (May 20)

- **Objective:** Enhance the `/analyze` Slack command to summarize specific Slack message permalinks (including their threads) or recent channel history, instead of just direct text input.

- **Key Changes & Implementation Details:**
    - **Removed Direct Text Summarization:** The `/analyze` command no longer summarizes text typed directly after it if that text is not a Slack permalink.
    - **Permalink Summarization:**
        - If the text provided to `/analyze` is a valid Slack message permalink (e.g., `https://workspace.slack.com/archives/C123/p162...`):
            - The `SlackAdapter` parses the link to extract `channel_id` and `message_ts`.
            - It then uses `client.conversations_replies` to fetch the full content of the linked message and all its replies (if it's a thread).
            - The compiled transcript of the thread/message is then sent for summarization.
    - **Channel History Summarization:**
        - If the text provided to `/analyze` is not a permalink (i.e., it's empty or contains a number):
            - The adapter attempts to parse the text as an integer for a message count.
            - If a valid positive integer is found, that count is used (capped at 1000).
            - If parsing fails or the text is empty, it defaults to `DEFAULT_CHANNEL_MESSAGE_COUNT` (currently 20).
            - It then uses `client.conversations_history` to fetch the specified number of messages from the channel where `/analyze` was invoked.
            - The compiled transcript of these channel messages (parent messages only, threads not fully expanded in this mode) is sent for summarization.
    - **`slack-sdk` Integration:** Added `slack-sdk` as a project dependency and integrated `AsyncWebClient` for making Slack API calls (`conversations.replies`, `conversations.history`, `users.info`).
    - **Configuration:**
        - Added `SLACK_BOT_TOKEN` to `src/config.py` (loaded from `.env`).
        - Updated `slack-manifest.yml` with a new `usage_hint` for `/analyze`: `"[slack_message_link] | [message_count]"` and added required OAuth scopes (`groups:history`, `im:history`, `mpim:history`, `users:read`).
    - **Helper Functions:**
        - `_parse_slack_permalink`: To extract channel and message timestamp from a URL.
        - `_fetch_user_name`: To get user names for transcripts (includes a simple in-request cache).
        - `_compile_transcript_from_messages`: To format fetched messages into a plain text string, including user names and filtering some message subtypes.
    - **Error Handling:** Added logging and fallback messages for API errors, missing configuration, or unparsable input.
    - **Documentation:** Updated `README.md` with new usage instructions for `/analyze` and the list of required Slack scopes.

- **Identified Slack Limitation:** Confirmed that Slack slash commands cannot be invoked directly from within a thread's reply box. The `/analyze` command must be used from the main channel message composer.

## Next Steps

- Thoroughly test the new `/analyze` command functionality:
    - Permalink summarization (for single messages and full threads).
    - Channel history summarization (default count and custom count).
    - Edge cases (invalid links, invalid counts, empty channels/threads, missing bot token).
- Consider future enhancements for channel history summarization, such as optionally expanding threads within the fetched history (more complex N+1 API call pattern).
- Review and refine the set of filtered message subtypes in `_compile_transcript_from_messages` if needed.

## MVP for `/praxis-run` Slack Command (Current Task)

- **Goal:** Enable users to execute any Praxis pipeline or plugin directly from Slack using `/praxis-run`.

- **Completed Implementation Steps:**
    - **Slack Manifest (`slack-manifest.yml`)**: Defined the new `/praxis-run` command with usage hints.
    - **Webhook Routing (`src/api/webhooks/router.py`)**:
        - Created a specific endpoint `/api/webhooks/slack_praxis_command` for `/praxis-run`.
        - This endpoint instantiates and uses the new `PraxisCommandAdapter`.
        - Refactored the existing `/analyze` (slack_thread_summary) endpoint to also be explicit in this router.
    - **Command Adapter (`src/api/webhooks/slack_command_adapter.py`)**:
        - Created `PraxisCommandAdapter` inheriting from `WebhookAdapter`.
        - **`parse()` method**: Implemented robust parsing for command text: 
            - `pipeline <pipeline_id> [param1=value1] ...`
            - `plugin <plugin_id> [input1=value1] ... [config='{json_string}']`
            - Uses `shlex.split` for argument parsing and `json.loads` for the plugin config string.
            - Populates `meta` with `action_type`, `target_id`, `execution_params`, and parsing status.
        - **`run_pipeline_async()` method**:
            - Retrieves parsed parameters from `parse()` output.
            - Sends an immediate ephemeral acknowledgement to Slack based on parsing success/failure.
            - If `action_type` is `RUN_PIPELINE`:
                - Gets `PipelineOrchestrator` from `DependencyContainer`.
                - Creates a task via `TaskManager`.
                - Builds `PipelineContext` with parameters.
                - Calls `orchestrator.run_pipeline(pipeline_id, context)` in an `asyncio.create_task`.
                - Returns the `task_id`.
            - If `action_type` is `RUN_PLUGIN`:
                - Gets `PluginExecutionService` from `DependencyContainer`.
                - Calls `plugin_execution_service.run_plugin_as_task(plugin_id, inputs, config)`.
                - Returns the `task_id`.
        - **`respond()` method**:
            - Polls `TaskManager.get_task_details(task_id)` for task status (`completed`, `failed`).
            - If completed, attempts to read `summary.txt` or `outputs.json` artifacts to include in the Slack message.
            - If failed, includes the error message from task details.
            - Sends a final message (success or error) back to the `response_url`.
    - **Plugin Execution Service (`src/services/plugin_execution_service.py`)**:
        - Created `PluginExecutionService` to handle running single plugins as tasks.
        - **`__init__()`**: Takes `DependencyContainer` and gets `TaskManager`, `ArtifactManager`, `StepRegistry`.
        - **`run_plugin_as_task()`**: 
            - Creates a unique `task_id` via `TaskManager` (e.g., `plugin_run:plugin_id`).
            - Creates a `PipelineContext` for the plugin run.
            - Launches `_execute_plugin_logic()` in an `asyncio.create_task`.
            - Returns the `task_id` immediately.
        - **`_execute_plugin_logic()`**: 
            - Gets plugin instance from `StepRegistry` using `plugin_id` and `config`.
            - Performs basic Pydantic `InputModel` validation for plugin inputs.
            - Invokes `plugin_instance.run()` (detecting modern vs. legacy signature).
            - Saves plugin outputs to `outputs.json` and simple types to individual `.txt` artifacts.
            - Updates `TaskManager` with step progress and final task status (`completed`/`failed`) and errors.
    - **Dependency Container (`src/core/dependency_container.py`)**:
        - Registered `PluginExecutionService`.
        - Added `get_plugin_execution_service()` method.

## Next Steps for `/praxis-run` & General

- **Thorough Testing of `/praxis-run`**:
    - Test running various existing pipelines with different parameters.
    - Test running several plugins directly, including those with and without Pydantic config/input models, and passing valid/invalid inputs and config JSON.
    - Verify Slack acknowledgements and final responses (content, formatting, error messages).
    - Check artifact generation for plugin runs.
- **Parameter Coercion/Validation (Advanced for Plugins)**:
    - While basic Pydantic validation is in `PluginExecutionService`, review if more advanced checks from `PluginExecutor._process_parameters` (e.g., required field checks *before* Pydantic model instantiation, file loading for `file:` prefixed params) are needed for robust Slack command usage.
    - Provide clearer error messages back to Slack if plugin-specific required parameters are missing (currently relies on Pydantic validation errors within `_execute_plugin_logic`).
- **Run all tests:** `pdm run pytest -v`.
- **Documentation:** Update user-facing documentation (e.g., `README.md`) for the new `/praxis-run` command, its syntax, and examples.

## `/praxis-list` and `/praxis-help` Slack Commands (Current Task)

- **Goal:** Implement `/praxis-list` to show available pipelines/plugins and `/praxis-help` to show details for a specific pipeline/plugin.

- **Completed Implementation Steps:**
    - **Slack Manifests (`slack-manifest.yml`, `slack-manifest.example.yaml`)**: 
        - Added `/praxis-list` and `/praxis-help` command definitions.
        - Ensured their `request_url` points to the same endpoint as `/praxis-run` (`/api/webhooks/slack_praxis_command`).
    - **Command Adapter (`src/api/webhooks/slack_command_adapter.py`)**:
        - **`parse()` method**: 
            - Extended to identify `/praxis-list` and `/praxis-help` based on the `command` field from Slack's payload.
            - For `/praxis-list`, parses the subcommand (e.g., `pipelines` or `plugins`) and sets `action_type` to `LIST_PIPELINES` or `LIST_PLUGINS`.
            - For `/praxis-help`, parses the type (`pipeline` or `plugin`) and the `target_id`, setting `action_type` to `HELP_PIPELINE` or `HELP_PLUGIN`.
        - **`run_pipeline_async()` method**:
            - Added logic to handle new action types (`LIST_PIPELINES`, `LIST_PLUGINS`, `HELP_PIPELINE`, `HELP_PLUGIN`).
            - For these actions:
                - Retrieves `PipelineRegistry` or `PluginService` from `DependencyContainer`.
                - Fetches pipeline/plugin lists or specific details.
                - Uses new helper functions (`_format_pipeline_help`, `_format_plugin_help`) to create formatted text output.
                - Sends this text directly back to Slack via the `response_url` as an ephemeral message.
                - Returns a result indicating a direct response was sent (e.g., `task_id: None`), so the main `respond()` method doesn't attempt to poll.
        - **Helper Functions (`_format_pipeline_help`, `_format_plugin_help`)**:
            - Created to generate user-friendly, Markdown-formatted help text for pipelines (showing parameters) and plugins (showing input fields and config fields from `PluginInfo`).
            - Correctly uses `PluginInfo.input_types` and `PluginInfo.config_fields`.
        - **`respond()` method**: Updated to check if `task_id` is `None` in the result. If so, it skips polling, as the response was handled directly by `run_pipeline_async`.

## Next Steps (Overall)

- **Thorough End-to-End Testing**: Test all three commands (`/praxis-run`, `/praxis-list`, `/praxis-help`) from Slack with various valid and invalid inputs.
- **Run all tests:** `pdm run pytest -v`.
- **Finalize Documentation:** Update `README.md` to include usage for `/praxis-list` and `/praxis-help`.

## Recent Activity

### Slack Slash Command Implementation Planning
**Date:** <Current Date>
**Status:** Completed

**Details:**
*   Conducted a deep analysis of UI/UX considerations for implementing `/praxis-pipeline` and `/praxis-plugin` Slack slash commands.
*   Developed a comprehensive, multi-step plan focusing on user-friendliness, discoverability, and robust error handling using Slack modals.
*   The plan covers:
    *   Core workflow for command invocation, modal-based selection, parameter input, and result notification.
    *   Specific Slack Block Kit elements to use for various parameter types.
    *   Detailed error handling within modals (`response_action: update` with `errors` object).
    *   Required changes to the Slack manifest (`slack-manifest.yml`).
    *   Backend implementation strategy, including interactivity endpoints, modal generation services, and integration with existing Praxis core services.
    *   A step-by-step implementation guide, prioritizing `/praxis-pipeline`.
    *   Potential future enhancements.
*   The detailed plan has been documented in `docs/@praxis-slack-commands-plan.md`.

### Slack Modal Commands Implementation (MVP)
**Date:** <Current Date>
**Status:** Core implementation completed

**Details:**
*   Implemented the modal-based flow for `/praxis-pipeline` and `/praxis-plugin` slash commands as per `docs/@praxis-slack-commands-plan.md`.
*   **Manifest & Config:** 
    *   `slack-manifest.yml` updated with new commands and a dedicated interactivity URL (`/api/v1/slack/interactivity`).
    *   `src/config.py` updated to load `SLACK_SIGNING_SECRET` and `SLACK_BOT_TOKEN`.
*   **Interactivity Endpoint (`src/api/webhooks/router.py`):**
    *   Created `/api/v1/slack/interactivity` endpoint.
    *   Implemented Slack request signature verification using `src/utils/slack_utils.py`.
    *   Router included in `src/main.py`.
*   **`/praxis-pipeline` Flow:**
    *   Handles `slash_command`: Fetches pipelines, opens an initial modal with a pipeline selection dropdown (`views.open`).
    *   Handles `block_actions` (pipeline selection): Fetches selected pipeline's definition, updates modal with dynamic parameter input fields (`views.update`).
    *   Handles `view_submission` (parameters submitted): Parses, validates parameters (coercing types like string, int, boolean, JSON for list/dict). Displays errors in modal if validation fails. If successful, sends an ack, clears modal, and asynchronously runs the pipeline via `PraxisCommandAdapter`.
*   **`/praxis-plugin` Flow:**
    *   Handles `slash_command`: Fetches plugins, opens an initial modal with a plugin selection dropdown.
    *   Handles `block_actions` (plugin selection): Fetches `PluginInfo`, updates modal with inputs for plugin arguments and a JSON text area for config.
    *   Handles `view_submission` (inputs/config submitted): Parses, validates inputs and config JSON. Displays errors in modal if validation fails. If successful, sends an ack, clears modal, and asynchronously runs the plugin via `PraxisCommandAdapter`.
*   Leveraged existing `PraxisCommandAdapter` for actual pipeline/plugin execution and final Slack response posting.

## Next Steps
*   **Comprehensive Testing:**
    *   Manually test `/praxis-pipeline` with various pipelines, parameter types (string, boolean, int, JSON for list/dict), valid/invalid inputs, required/optional fields.
    *   Manually test `/praxis-plugin` with various plugins, different input types, valid/invalid JSON for config.
    *   Verify Slack modal updates correctly, error messages appear inline, and final results are posted back.
    *   Check behavior with empty parameter/input lists, empty config.
*   **Refinements (based on testing):**
    *   Adjust Slack Block Kit element constraints (text lengths for labels, placeholders, titles) if needed.
    *   Improve error messages or user guidance in modals.
*   **Documentation:** Update internal and any user-facing documentation for the new modal commands.
*   **Run all tests:** `pdm run pytest -v` to check for regressions.

### `/praxis-agent` Slack Command Implementation
**Date:** <Current Date>
**Status:** Implemented

**Details:**
*   Added a new Slack slash command `/praxis-agent` to allow users to interact with the Praxis chat agent in a one-shot manner from Slack.
*   **Manifest Files:** `slack-manifest.yml` and `slack-manifest.example.yaml` updated to include the `/praxis-agent` command, pointing to the existing interactivity endpoint (`/api/v1/slack/interactivity`).
*   **Chat Logic (`src/cli/chat.py`):**
    *   Created `run_agnostic_agent_for_slack` function, which adapts the CLI's `one_shot_chat` logic.
    *   This function initializes `MCPTools` and the `Agent`.
    *   It collects the agent's full streamed response into a single string.
    *   Returns the response string and any error message.
*   **Webhook Router (`src/api/webhooks/router.py`):**
    *   The `handle_slack_interactivity` function now handles the `/praxis-agent` command.
    *   It extracts the user's prompt from the payload.
    *   Sends an immediate acknowledgment to Slack.
    *   Calls `run_agnostic_agent_for_slack` in a background task.
    *   Posts the agent's full response or an error message back to Slack using the `response_url`.
*   **Configuration (`src/config.py`):**
    *   Added `MCP_URL` and `MCP_TRANSPORT` to the `Settings` class, configured via `PRAXIS_MCP_URL` and `PRAXIS_MCP_TRANSPORT` environment variables, with defaults.

## Next Steps
*   **Comprehensive Testing:**
    *   Thoroughly test the `/praxis-agent` command in Slack with various prompts, including those that might trigger MCP tools.
    *   Test error conditions (e.g., MCP server down, invalid prompts).
*   Review and refine Slack message formatting for long agent responses (currently truncates).
*   Run all tests: `pdm run pytest -v`.
*   Update any relevant user documentation for the new `/praxis-agent` command.

### CI Test Stability: Refactored `test_slack_parse` with Mocking
**Date:** <Current Date>
**Status:** Completed

**Details:**
*   Addressed a recurring CI failure in `tests/webhooks/test_adapters.py::test_slack_parse`. The failure was due to the test expecting a `channel_not_found` error (implying `SLACK_BOT_TOKEN` was present), while in CI the token was not configured, leading to an earlier exit with a "token not configured" message.
*   Refactored `test_slack_parse` into two distinct unit tests:
    *   `test_slack_parse_no_token`: Explicitly mocks `settings.SLACK_BOT_TOKEN` to be `None` and asserts the correct "token not configured" behavior.
    *   `test_slack_parse_channel_not_found`: Mocks `settings.SLACK_BOT_TOKEN` to simulate its presence and then mocks the `AsyncWebClient` to raise a `SlackApiError` for `channel_not_found`. This isolates the test to the specific error condition it was originally intended to cover.
*   This change ensures tests are independent of environment-specific token configurations, making them more robust and contributor-friendly for an open-source project.
*   All 282 tests passed locally after this refactoring.

## Next Steps

*   Commit the changes to `tests/webhooks/test_adapters.py`.
*   Push the updated `pr-11` branch to the remote repository.
*   Monitor the GitHub Actions run for the associated Pull Request to confirm the `test_slack_parse` failure is resolved in CI.
*   Continue with other planned testing and documentation updates for the Slack command features.

## Completed

*   **Fix TypeError in Slack Interactivity Handler**:
    *   Identified that `DependencyContainer.get_pipeline_registry()` and `DependencyContainer.get_plugin_service()` were being called as class methods instead of instance methods in `src/api/webhooks/router.py`.
    *   Modified `src/api/webhooks/router.py` within the `handle_slack_interactivity` function to instantiate `DependencyContainer` (as `container = DependencyContainer()`).
    *   Updated calls to use the instance: `container.get_pipeline_registry()` and `container.get_plugin_service()`.
    *   Corrected method call from `pipeline_registry.get_all_pipeline_definitions()` to `pipeline_registry.get_all()`.
    *   Added `from fastapi import Response` to imports in `src/api/webhooks/router.py`.
*   **Attempted Cleanup**: 
    *   Multiple attempts were made to remove an erroneously added block of code (new `/events` endpoint and helper functions) at the end of `src/api/webhooks/router.py`. These attempts were not fully successful, but the core TypeError fix should be effective.
*   **Fix Slack Modal `invalid_arguments` Error (Round 1)**:
    *   Identified that `dispatch_action: True` was causing an `invalid_arguments` error from the Slack API for `static_select` elements within `input` blocks.
    *   Removed `dispatch_action: True` from the modal definitions for `/praxis-pipeline` and `/praxis-plugin` in `src/api/webhooks/router.py`.
*   **Fix Slack Modal Interaction Flow (Round 2 - Accessory Issue)**:
    *   Identified that removing `dispatch_action: True` prevented the modal from triggering updates upon selection.
    *   Restructured the initial modal for `/praxis-pipeline` and `/praxis-plugin` in `src/api/webhooks/router.py` (attempted to use `section` with `accessory` and `dispatch_action: True`).
    *   This still resulted in `invalid_arguments` error: `[ERROR] invalid additional property: dispatch_action [json-pointer:/view/blocks/0/accessory]`, indicating `dispatch_action` is not allowed on an `accessory` in the first block of a `views.open` call.
*   **Fix Slack Modal Interaction Flow (Round 3 - Actions Block)**:
    *   Restructured the initial modal again for `/praxis-pipeline` and `/praxis-plugin` in `src/api/webhooks/router.py`:
        *   Used a `section` block for descriptive text.
        *   Placed the `static_select` element within a separate, subsequent `actions` block.
        *   Kept `dispatch_action: True` on the `static_select` element, which is valid within an `actions` block.

## Next Steps

*   Manually verify the removal of the extraneous code block at the end of `src/api/webhooks/router.py` (lines approx. 715-728) that the automated edits struggled with.
*   Thoroughly test the Slack interactivity features, especially those involving pipeline and plugin selection modals, to ensure the fix works as expected and no new issues were introduced.
*   Review the overall structure of `DependencyContainer` instantiation in the webhooks. Consider if a FastAPI dependency injection approach would be cleaner for managing its lifecycle (e.g., request-scoped or singleton) rather than manual instantiation in each handler if it's used more broadly.

## Task: Debug and Fix Slack Plugin Artifact Upload and Pydantic Model Conversion

**Date:** 2025-05-20

**Status:** Completed

**Summary of Changes:**

This task focused on resolving two primary issues affecting Slack plugin execution:
1.  **Pydantic Model Conversion:** The `inputs` argument in plugin `run` methods (when executed via `PluginExecutionService` for `/praxis-plugin`) was arriving as a `dict` instead of the expected Pydantic model instance. This has been fixed at the framework level.
2.  **Artifacts Not Uploaded to Slack:** Artifacts generated by plugins were not being registered in the `task_history.json` and thus not uploaded to Slack. This has been fixed.

**Detailed Breakdown of Fixes:**

*   **Pydantic Model Handling (Framework Fix):**
    *   Identified that `PluginExecutionService` was not correctly discovering a plugin's Pydantic input model if it was defined using `input = MyModel` (as opposed to `InputModel = MyModel`).
    *   Modified `PluginExecutionService._execute_plugin_logic` to check for both `plugin_instance.InputModel` and `plugin_instance.input` when attempting to find and instantiate the Pydantic input model.
    *   This ensures that plugins like `WebScrapePlugin` (which uses `input = WebScrapeInput`) now correctly receive their `inputs` argument as a Pydantic model instance when run via the `/praxis-plugin` command, without needing plugin-specific workarounds for this issue.
    *   The previous workaround in `WebScrapePlugin.run()` has been removed.

*   **Artifact Registration and Upload:**
    *   **Identified Root Cause:** The `TaskManager` was creating its own local instance of `ArtifactManager` instead of using the shared instance from the `DependencyContainer`.
    *   **Fix Implemented:** Modified `TaskManager.__init__` to retrieve and use the `ArtifactManager` instance from the `DependencyContainer`.
    *   Confirmed that with this fix, artifacts are correctly logged in `task_history.json` and uploaded to Slack.

*   **Error Handling for Slack Interactivity:**
    *   Addressed errors like `Slack interactivity: Missing 'payload' for interactivity or 'command' for slash command.`
    *   Modified `src.api.webhooks.router.handle_slack_interactivity` to log these as warnings and return HTTP 200 OK.

*   **Logging Cleanup:**
    *   Removed extensive diagnostic logging added during debugging phases.

**Final Outcome:**
*   Plugins executed via Slack (e.g., `/praxis-plugin web_scrape`) now complete successfully.
*   Pydantic input models are correctly passed to plugins when run via `PluginExecutionService`.
*   All relevant artifacts generated by plugins are correctly registered and uploaded to Slack.
*   Spurious errors in Slack interactivity handling have been mitigated.

## Last Session Summary: Code Review of Recent Changes

**Objective:** Review recent codebase modifications, assess adherence to best practices, identify potential issues, and check for necessary testing.

**Key Changes Reviewed:**

*   **`PraxisCommandAdapter` (Slack Integration):**
    *   Extensive logging added for debugging.
    *   Refined logic for command parsing (`run_pipeline_async`) and execution dispatch.
    *   Significantly reworked `respond` method for detailed artifact handling:
        *   Polling for task completion.
        *   Identifying key artifacts for upload.
        *   Reading artifact content (text, JSON, binary).
        *   Uploading artifacts to Slack.
        *   Constructing comprehensive summary messages.
*   **`ArtifactManager`:**
    *   Modified `__init__` to accept a `DependencyContainer` for better DI.
    *   Added logging for artifact save command creation.
*   **`PipelineContext`:**
    *   Enhanced logging in `save_artifact`.
*   **`TaskManager`:**
    *   Updated to retrieve `ArtifactManager` via the dependency container.
    *   Improved logging in artifact history middleware and task record appending.
    *   Refined logic in `_update_overall_task_status_from_progress` for more accurate task status determination (completed, failed, running, completed_with_errors).
*   **`WebScrapePlugin`:**
    *   Minor logging adjustments.
*   **`PluginExecutionService`:**
    *   Significant modifications to `run_plugin_as_task` for:
        *   Deeper inspection of plugin instances.
        *   Revised logic for discovering and instantiating Pydantic `InputModel`s (checking `InputModel` and `input` attributes on the plugin class).
        *   Attempting Pydantic model instantiation and falling back to raw dictionary inputs if needed.
        *   Calling the plugin's `run` method with the appropriate arguments based on model instantiation success and method signature.
        *   Enhanced logging throughout the input processing and plugin invocation stages.

**Assessment:**

*   **Necessity of Changes:**
    *   Logging: Largely beneficial for current debugging; levels might need adjustment later.
    *   `PraxisCommandAdapter`: Refinements to `run_pipeline_async` seem good. The `respond` method's new features for artifact uploading are valuable but add complexity.
    *   `PluginExecutionService`: Changes to input handling are critical and aim to fix previous Pydantic model issues. Their necessity depends on whether a simpler fix was viable.
    *   `TaskManager` & `ArtifactManager`: DI improvements are good practice. Status logic refinement is important.
*   **Potential Issues & Risks:**
    *   **Complexity:** `PraxisCommandAdapter.respond` is now very complex and could be hard to maintain/test.
    *   **Regressions:** High risk in `PluginExecutionService` if the new input handling doesn't cover all plugin patterns.
    *   **`TaskManager` Status:** Edge cases in DAGs might still challenge the status aggregation logic.
*   **Adherence to Best Practices (`testing.md`, `development.md`):**
    *   Development: Mostly good (DI, error handling). Modularity of `PraxisCommandAdapter.respond` is a concern.
    *   Testing: **Major Gap.** No new tests were added for these substantial changes.
*   **Breaking Changes:** Possible in `PluginExecutionService` if plugin invocation is not universally compatible. Incorrect Slack messages/uploads from `PraxisCommandAdapter` are also possible.

**Recommendations & Next Steps:**

1.  **CRITICAL: Write Tests:**
    *   Unit tests for `PluginExecutionService.run_plugin_as_task` (various plugin input/signature patterns).
    *   Unit tests for `PraxisCommandAdapter.respond` (mocking dependencies, testing artifact scenarios, message construction).
    *   Unit tests for `TaskManager._update_overall_task_status_from_progress`.
    *   Integration tests for the full Slack command -> plugin execution -> artifact upload flow.
2.  **Refactor `PraxisCommandAdapter.respond`:** Decompose into smaller, more focused helper methods to improve readability, testability, and maintainability.
3.  **Verify `PluginExecutionService` Logic:** Double-check the necessity and robustness of the new input model discovery and invocation logic.
4.  **Review Logging Levels:** After stabilization, adjust verbose `INFO` logs to `DEBUG` where appropriate for production.
5.  **Run All Existing Tests:** Execute the current test suite to catch any immediate regressions.

**Overall:** The changes aim to improve functionality and debuggability but have significantly increased complexity in some areas and critically lack automated tests, posing a risk of regressions and making future maintenance harder.