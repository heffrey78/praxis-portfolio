# Praxis Pipeline Examples

This directory contains example pipeline definitions (`.yaml` files) demonstrating various Praxis features and plugin combinations.

## Pipeline: `conditional_ticket_routing`

**File**: `conditional_ticket_routing.yaml`

### Overview

This pipeline demonstrates a practical workflow using the `data_extractor` and `condition_if` plugins. It takes a text description of a task or support ticket, extracts structured information (like priority and assignee) using an AI model, and then routes the workflow down different paths based on the extracted priority.

This example showcases:

1.  **AI-based Data Extraction**: Using `data_extractor` with a defined JSON schema to pull structured fields from unstructured text.
2.  **Conditional Logic**: Using `condition_if` to evaluate a condition based on extracted data.
3.  **Conditional Branching**: Using the `.true` and `.false` dependency suffixes to control which steps run based on the `condition_if` result.

### Running the Pipeline

You can run this pipeline using the `praxis pipeline run` command. You must provide the ticket description text via the `--param` or `-p` flag.

**Example 1: High Priority Input**

```bash
pdm run praxis pipeline run conditional_ticket_routing -p ticket_description="System offline, critical failure reported by CEO. Assign to Bob."
```
*Expected Outcome*: The step `alert_high_priority` should run, displaying an ERROR message.

**Example 2: Standard Priority Input**

```bash
pdm run praxis pipeline run conditional_ticket_routing -p ticket_description="User requested password reset. Priority is Medium. Assign to Alice."
```
*Expected Outcome*: The step `notify_standard_priority` should run, displaying an INFO message.

*(Note: Running these requires a configured AI provider, like OpenAI, accessible to Praxis)*

### Pipeline Breakdown

1.  **`extract_details` Step**:
    *   **Plugin**: `data_extractor`
    *   **Purpose**: Reads the input `ticket_description` text and uses an AI model to extract structured data based on a defined schema.
    *   **Configuration (`config`)**:
        *   `input_context_key: "ticket_description"`: Tells the plugin to use the value passed via the `ticket_description` pipeline parameter as its input text.
        *   `extraction_schema`: Defines the desired output structure. In this case, it looks for `priority` (enum: High, Medium, Low) and an optional `assignee` (string).
        *   `output_context_key: "ticket_data"`: Specifies that the extracted data (as a Python dictionary) should be saved back into the pipeline context under the key `ticket_data`.
        *   `output_artifact_filename: "ticket_data.json"`: The extracted data will also be saved as a JSON file in the task's artifact directory.
        *   `provider_config: { model: "gpt-4o" }`: Specifies which AI model to use for the extraction.

2.  **`check_priority` Step**:
    *   **Plugin**: `condition_if`
    *   **Purpose**: Evaluates whether the extracted priority is "High".
    *   **Dependency**: `depends_on: [extract_details]` - Runs only after `extract_details` is complete.
    *   **Configuration (`config`)**:
        *   `conditions`: A list containing one condition.
        *   `input_value_path: "ticket_data.priority"`: Specifies the value to check. It uses dot notation to access the `priority` field within the `ticket_data` dictionary that was put into the context by the previous step.
        *   `operator: "equals"`: The comparison operator.
        *   `comparison_value: "High"`: The value to compare against.
    *   **Outcome**: The `DAGExecutor` internally stores the boolean result (True or False) of this step.

3.  **`alert_high_priority` Step**:
    *   **Plugin**: `display_message` (A simple utility plugin)
    *   **Purpose**: Displays an urgent message if the priority was High.
    *   **Dependency**: `depends_on: [check_priority.true]` - This is the key conditional dependency. This step only runs if the `check_priority` step evaluated to `True`.
    *   **Configuration (`config`)**:
        *   `message`: The text to display. (Note: The example uses `{{...}}` syntax, but `display_message` might not support templating yet).
        *   `level: "ERROR"`: Sets the log level for the message.

4.  **`notify_standard_priority` Step**:
    *   **Plugin**: `display_message`
    *   **Purpose**: Displays a standard notification if the priority was *not* High.
    *   **Dependency**: `depends_on: [check_priority.false]` - This step only runs if the `check_priority` step evaluated to `False`.
    *   **Configuration (`config`)**:
        *   `message`: The text to display.
        *   `level: "INFO"`: Sets the log level.

### Key Concepts Illustrated

*   **Data Extraction**: Transforming unstructured text into structured data using AI.
*   **Context Propagation**: Passing data (`ticket_data`) between steps via the `PipelineContext`.
*   **Conditional Evaluation**: Making decisions based on runtime data using `condition_if`.
*   **Conditional Branching**: Controlling pipeline flow using `.true` and `.false` dependencies. 