# Praxis Slack Commands: Implementation Plan

## I. Introduction

**Goal:** To implement user-friendly Slack slash commands, specifically `/praxis-pipeline` and `/praxis-plugin`, that utilize Slack's modal capabilities for selecting pipelines/plugins and inputting their parameters.

**Benefits:**
*   **Enhanced User Experience (UX):** Simplifies interaction compared to complex CLI-style commands in Slack.
*   **Improved Discoverability:** Users can easily browse available pipelines and plugins with their descriptions.
*   **Reduced Input Errors:** Structured modal inputs with hints and validation minimize user mistakes.
*   **Guided Workflow:** Multi-step modals guide users through selection and configuration.

## II. Core Workflow (Shared for Pipeline & Plugin)

This workflow outlines the interaction flow from command invocation to receiving results.

1.  **Command Invocation:**
    *   User types `/praxis-pipeline [optional_initial_query]` or `/praxis-plugin [optional_initial_query]` in Slack.
    *   *UX Consideration:* The `[optional_initial_query]` could potentially be used to pre-filter or pre-select in the selection modal, though this is an advanced refinement.

2.  **Initial Modal (Selection View):**
    *   The Praxis backend receives the command and calls Slack's `views.open` API.
    *   **Title:** "Select a Pipeline to Run" or "Select a Plugin to Run".
    *   **Content:**
        *   A `static_select` dropdown element (or `external_select` if the list of items exceeds ~20-30, requiring dynamic server-side filtering).
            *   **Label:** "Choose a pipeline" or "Choose a plugin".
            *   **Options:** Dynamically populated. Each option should display `Name (Short Description)` for clarity. The `value` for each option will be the unique `pipeline_id` or `plugin_id`.
            *   **`dispatch_action: true`:** Set on the select element. This ensures that when a user makes a selection, a `block_actions` payload is immediately sent to the backend, allowing the modal to be updated in place without requiring an explicit "Next" button.
    *   **`private_metadata`:** A JSON string storing essential context, e.g.,
        `{ "flow_type": "pipeline_selection", "response_url": "SLACK_RESPONSE_URL", "channel_id": "SLACK_CHANNEL_ID", "user_id": "SLACK_USER_ID" }`. The `response_url` is crucial for sending asynchronous messages back to Slack.
    *   **`callback_id`:** A unique identifier for the view, e.g., `praxis_selection_modal`.

3.  **User Selection & Modal Update (Parameter Configuration View):**
    *   The user selects a pipeline/plugin from the dropdown.
    *   Slack sends a `block_actions` payload to the app's interactivity endpoint.
    *   The backend:
        *   Identifies the selected `item_id` (pipeline or plugin).
        *   Retrieves the detailed definition (parameters for a pipeline, or input/config model for a plugin).
        *   Constructs a new view definition for parameter input.
        *   Calls `views.update` using the `view_id` from the payload to replace the content of the current modal with the parameter input form.
    *   **Updated Modal Content (Parameter Input View):**
        *   **Title:** "Configure: `[Selected Pipeline/Plugin Name]`"
        *   **Blocks:** Dynamically generated `input` blocks for each required parameter/field.
            *   **Input Type Mapping (Praxis Param Type -> Slack Block Kit Element):**
                *   `string`: `plain_text_input`. Use `multiline: true` for potentially long text.
                *   `integer`/`float`: `plain_text_input`. Backend will validate for numeric type. (Slack's `number_input` is an option but `plain_text_input` with validation is often more flexible for initial implementation).
                *   `boolean`: `static_select` with "True" and "False" options, or `radio_buttons`.
                *   `list` (of simple types like string, number): `plain_text_input` with `multiline: true`, instructing the user to provide comma-separated or newline-separated values. Backend will parse.
                *   `dict` / `list` (of complex objects) / Pydantic models for plugin `config`: `plain_text_input` with `multiline: true`, expecting a JSON or YAML formatted string. Provide clear instructions and a `hint_text`.
            *   **Labels:** Clear, descriptive names for each parameter.
            *   **Hint Text (`hint`):** Use parameter descriptions from definitions to guide the user.
            *   **Default Values:** Pre-fill inputs with default values if available.
            *   **Required/Optional:** Clearly mark fields. Slack `input` blocks have an `optional` boolean property.
        *   **Submit Button:** Labelled "Run Pipeline" or "Run Plugin".
        *   **`private_metadata`:** Updated context, e.g.,
            `{ "flow_type": "parameter_submission", "item_id": "[selected_id]", "response_url": "...", "channel_id": "...", "user_id": "..." }`.
        *   **`callback_id`:** Can remain `praxis_selection_modal` or a more specific one like `praxis_parameter_modal`.

4.  **User Parameter Submission & Execution Trigger:**
    *   User fills in the parameters and clicks the "Run" button.
    *   Slack sends a `view_submission` payload to the app's interactivity endpoint.
    *   The backend:
        *   Parses `private_metadata` to get `item_id` and other context.
        *   Extracts parameter values from `view.state.values`.
        *   **Crucial UX - Validation:** Performs comprehensive server-side validation of the submitted parameters against the pipeline/plugin definition.
            *   **If Validation Fails:** Respond to the `view_submission` with a `response_action: update` and an `errors` object. This updates the modal in place, displaying specific error messages next to the problematic input fields. Example error response:
                ```json
                {
                  "response_action": "update",
                  "view": {
                    // ... (full view definition identical to the one submitted, but with errors) ...
                    "callback_id": "praxis_parameter_modal",
                    "blocks": [
                      // ... input blocks ...
                    ],
                    "errors": {
                      "block_id_for_param_X": "This value must be a valid URL.",
                      "block_id_for_param_Y": "A number is required."
                    }
                  }
                }
                ```
            *   **If Validation Succeeds:**
                1.  Respond *immediately* to the `view_submission` with an empty `200 OK` HTTP response, or `{"response_action": "clear"}` to close the modal. This is vital to meet Slack's 3-second timeout.
                2.  Asynchronously (e.g., in a background task):
                    *   Send an initial ephemeral message to the user (using the stored `response_url` or to the `channel_id`):
                        "✅ Pipeline/Plugin `[Item Name]` accepted. Processing started... Task ID: `[task_id]`"
                    *   Invoke the appropriate Praxis core service (e.g., `PraxisCommandAdapter.run_pipeline_async` or a similar method for plugins) with the validated parameters and `task_id`.

5.  **Result Notification & Follow-up:**
    *   The existing mechanism in `PraxisCommandAdapter.respond()` (or similar) which polls for task status will be used.
    *   Upon task completion (success or failure):
        *   Post a message to the user/channel (using `response_url` or `channel_id`).
        *   **Content:** Clear indication of success or failure, Task ID, key results, and any error messages.
        *   *UX Enhancement:* For successful runs producing artifacts, if artifacts have accessible URLs, include direct links in the message.
        *   *UX Enhancement:* Consider using `chat.update` to update the initial "Processing started..." message with the final status, creating a cleaner history, though new messages are also acceptable.

## III. Slack Manifest Changes (`slack-manifest.yml`)

The `slack-manifest.yml` (or `slack-manifest.yaml`) file needs to be updated to declare the new slash commands and ensure interactivity is enabled.

```yaml
# Ensure your existing bot_user, scopes, and settings are preserved.
# Add or update the following sections:

features:
  bot_user:
    # ... your existing bot_user config ...
  slash_commands:
    - command: /praxis-pipeline
      description: Select and run a Praxis pipeline via an interactive modal.
      should_escape: false # Typically false for modern Slack apps
    - command: /praxis-plugin
      description: Select and run a Praxis plugin via an interactive modal.
      should_escape: false

settings:
  interactivity:
    is_enabled: true
    request_url: https://your-praxis-app-url.com/api/v1/slack/interactivity # Replace with your actual URL
    # Ensure your app has a publicly accessible HTTPS endpoint for this.
  org_deploy_enabled: false # Or true, depending on your distribution model
  socket_mode_enabled: false # If using HTTP, otherwise true if using Socket Mode

# Ensure necessary oauth_config and scopes are present, e.g.:
# oauth_config:
#   scopes:
#     bot:
#       - commands
#       - chat:write
#       - chat:write.public (if posting to channels, not just ephemeral)
#       - files:read (if planning to access files linked by users)
```
*Ensure the `request_url` points to the correct endpoint in your Praxis backend that will handle Slack interactive payloads.*

## IV. Backend Implementation Details

*   **Interactivity Endpoint:**
    *   A new FastAPI (or your web framework's) router and endpoint(s) likely within `src/api/webhooks/slack_router.py` (or a dedicated `slack_interactive_router.py`).
    *   This endpoint will handle POST requests from Slack for:
        *   `slash_commands` (initial invocation).
        *   `block_actions` (e.g., when a pipeline is selected from the dropdown).
        *   `view_submission` (when the parameter modal is submitted).
    *   **Security:** CRITICAL - This endpoint MUST verify the Slack request signature using your app's Signing Secret.
*   **Modal Generation Service/Helpers:**
    *   Create utility functions or classes (e.g., `SlackModalBuilder`) to dynamically construct the JSON for Block Kit modals.
    *   These builders will take `PipelineDefinition` or `PluginInfo` objects as input and generate the appropriate Slack view JSON.
    *   This keeps the routing logic clean and centralizes modal UI generation.
*   **State and Context Management:**
    *   Primarily rely on the `private_metadata` field within Slack views to pass state between modal updates (e.g., which pipeline was selected, `response_url`).
    *   The `response_url` provided by Slack in command invocations and interactions is key for sending asynchronous messages (like task updates).
*   **Praxis Core Services Integration:**
    *   Leverage existing services from the `DependencyContainer`:
        *   `PipelineRegistry` / `PluginService`: To fetch lists and definitions.
        *   `TaskManager`: To create and track tasks.
        *   `PipelineOrchestrator` (likely via an adapter like `PraxisCommandAdapter`): To initiate pipeline/plugin execution.
*   **Asynchronous Task Execution:**
    *   All actual pipeline/plugin execution must happen in background tasks (e.g., using `asyncio.create_task`, Celery, or FastAPI's `BackgroundTasks`) to ensure the interactivity endpoint can respond to Slack within its 3-second timeout.

## V. Step-by-Step Implementation Plan

Prioritize `/praxis-pipeline` first, then adapt for `/praxis-plugin`.

1.  **Manifest Update & Basic Setup:**
    *   Update `slack-manifest.yml` with the `/praxis-pipeline` command and interactivity settings. Redeploy/reinstall Slack app if necessary.
    *   Create the basic structure for the Slack interactivity endpoint in the backend. Implement Slack request signature verification.
2.  **Initial Command Handler (`/praxis-pipeline`):**
    *   In your interactivity router, handle the `/praxis-pipeline` command.
    *   Fetch all available pipeline definitions using `PipelineRegistry`.
    *   Use the `SlackModalBuilder` to generate the JSON for the "Select Pipeline" modal (View 1) with the dynamic dropdown.
    *   Call `slack_client.views_open` to display this modal to the user. Store `response_url`.
3.  **Handle Pipeline Selection (`block_actions`):**
    *   In the interactivity endpoint, add logic to handle `block_actions` payloads (specifically from the pipeline selection dropdown).
    *   Extract the `selected_pipeline_id` and the `view_id`.
    *   Fetch the full `PipelineDefinition` for the selected pipeline.
    *   Use `SlackModalBuilder` to generate the JSON for the "Configure Pipeline" modal (View 2 - parameter inputs).
    *   Call `slack_client.views_update` with the `view_id` and the new view JSON. Pass relevant context (like `selected_pipeline_id`, `response_url`) via `private_metadata`.
4.  **Handle Parameter Submission (`view_submission`):**
    *   Add logic to handle `view_submission` payloads.
    *   Extract `pipeline_id` from `private_metadata` and parameter values from `view.state.values`.
    *   **Implement Parameter Validation:** Critically important. If validation fails, construct the `errors` object and use `response_action: "update"` to re-render the modal with error messages.
    *   If valid:
        *   Respond with an empty `200 OK` or `{"response_action": "clear"}`.
        *   Asynchronously:
            *   Send the initial "Pipeline accepted..." ephemeral message via `response_url`.
            *   Call the Praxis core logic to enqueue and run the pipeline (e.g., through `PraxisCommandAdapter.run_pipeline_async`).
5.  **Result Handling Integration:**
    *   Ensure the existing task polling mechanism correctly uses the `response_url` or `channel_id` (from `private_metadata`) to post the final success/failure message.
6.  **Refinements for `/praxis-pipeline`:**
    *   Thoroughly test various parameter types (boolean, list, etc.) and their rendering/parsing.
    *   Ensure help text, default values, and required field indicators are correctly displayed.
7.  **Implement `/praxis-plugin`:**
    *   Add `/praxis-plugin` to `slack-manifest.yml`.
    *   Adapt the command handler, selection logic, and parameter modal generation for plugins (using `PluginService`, `PluginInfo`, `input_model`, `config_model`).
    *   For `config_model` (which is often a Pydantic model), initially use a multi-line text input expecting JSON/YAML.
8.  **Comprehensive Testing:**
    *   Extensive manual testing within Slack for both commands, various pipelines/plugins, valid and invalid inputs.
    *   Unit tests for `SlackModalBuilder` logic.
    *   Consider integration tests for the Slack interaction flow if feasible.
9.  **Documentation:**
    *   Update internal documentation about the Slack integration, command usage, and interactivity endpoint details.
    *   If user-facing docs are created, describe how to use the new slash commands.
10. **Update `task-progress.md`:** As per custom instructions, document the completion of this planning phase and what's next (implementation).
11. **Run All Tests:** As per custom instructions, run `pdm run pytest -v`.

## VI. Future Enhancements (Post-MVP)

*   **`external_select`:** For very long lists of pipelines/plugins, switch the selection dropdown to `external_select` to enable server-side searching/pagination as the user types.
*   **"Recent" / "Favorite" Runs:** Allow users to quickly re-run recently used or favorited pipeline/plugin configurations.
*   **Advanced Parameter Inputs:**
    *   For `list` parameters, explore an "Add Item" button that pushes a new modal view for each item.
    *   For `dict` or Pydantic `config_model`s, investigate dynamically generating a more structured form instead of a raw JSON/YAML input, if feasible with Block Kit limitations.
*   **Direct File Input:** If Praxis pipelines/plugins frequently require actual file uploads (not just URLs), research best practices for handling file uploads in conjunction with Slack modals (e.g., uploading to Slack first, then referencing the file).
*   **Enhanced Progress Updates:** More granular progress updates in Slack if the pipeline execution framework supports it.
*   **Web UI Deep Linking:** Link task IDs or artifact mentions in Slack messages to a specific page in a Praxis web UI (if one exists/is planned).

This plan provides a robust foundation for creating a highly effective and user-centric Slack integration for Praxis. 