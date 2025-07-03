# Praxis - BACKEND API

![Backend Tests](https://github.com/praxis-ai-toolkit/src/actions/workflows/backend-tests.yml/badge.svg)

Praxis is a flexible, pipeline-based system for executing graphs. It supports parallel execution, multiple content types, and plugin-based extensibility.

## Features

- **Pipeline-Based Processing**: Define complex workflows using YAML configurations
- **Enhanced Control Flow**: Native support for conditional execution, loops (for-each, count, while), and branching
- **Parallel Execution**: Automatically parallelize independent processing steps
- **Plugin System**: Easily extend functionality with custom plugins
- **Artifact Management**: Organized storage of processing outputs
- **Progress Tracking**: Real-time status updates for pipeline execution
- **Programmatic API**: Build pipelines programmatically with the PipelineBuilder API

## Installation


## CLI Usage

Make sure to install the cli for dev mode
```bash
pdm install --dev 
```

### Using PDM

Run commands directly using `pdm run`:
```bash
pdm run praxis --help
pdm run praxis pipeline list
pdm run praxis pipeline run <pipeline-id> [parameters]
```

### Available Commands


### MCP Server (required for praxis agent NLP interface)

Open a new terminal and run:
```
pdm run mcp-dev
```

### MLflow - Experiment Tracking

Praxis includes integrated MLflow tracking for monitoring agent conversations and pipeline experiments. MLflow automatically tracks metrics, parameters, and artifacts during agent interactions.

#### Starting MLflow UI

To view your experiment tracking data:

```bash
# Start MLflow UI 
pdm run mlflow ui
```

The MLflow UI will be available at: **http://localhost:5000**

#### What MLflow Tracks

MLflow automatically captures the following data during agent conversations:

**Metrics:**
- `execution_time_seconds` - Duration of each agent conversation
- `response_length` - Length of agent responses

**Tags:**
- `session_id` - Unique conversation session identifier
- `agent_name` - Which agent handled the conversation
- `model` - AI model used (e.g., gpt-4, claude-3)
- `tools_count` - Number of tools available to the agent

**Artifacts:**
- `conversation_history/` - Complete conversation history as JSON files

#### Data Storage

- **Location**: `mlruns/` directory in project root
- **Experiment Name**: "OpenAI Agent"
- **Auto-tracking**: Enabled by default for all agent conversations

#### Advanced MLflow Commands

```bash
# List all experiments
pdm run mlflow experiments list

# Search runs with specific criteria
pdm run mlflow runs list --experiment-id 0

# Export artifacts from a specific run
pdm run mlflow artifacts download --run-id <run-id>
```

For detailed MLflow usage and configuration, see [`docs/mlflow-guide.md`](docs/mlflow-guide.md).

#### Pipelines

Below is a list of all available pipelines. You can view details for any pipeline with:

```bash
praxis pipeline show <pipeline-id>
```

To run a pipeline:

```bash
praxis pipeline run <pipeline-id> --param key1=value1 --param key2=value2
```

| Pipeline ID                  | Description                                      | Required Parameters         | Example Command                                                                 |
|------------------------------|--------------------------------------------------|----------------------------|---------------------------------------------------------------------------------|
| `web_scrape`                 | Scrapes and analyzes web content                 | `url`                      | `praxis pipeline run web_scrape --param "url=https://example.com"`               |

> _Tip: Use `praxis pipeline show <pipeline-id>` for detailed information about a specific pipeline, including all parameters and steps._

#### Task History

- List task history:
```bash
# Show all tasks (with truncated IDs)
praxis task_history list

# Show all tasks with full IDs
praxis task_history list --full-ids
```

- Show detailed task information:
```bash
# Using truncated ID (first 8 characters)
praxis task_history show 80b73517

# Using full task ID
praxis task_history show 80b73517-8c91-416e-86c1-dcc8999f7931
```

- Clear task history:
```bash
# Interactive mode (will ask for confirmation)
praxis task_history clear

# Force clear without confirmation
praxis task_history clear --force
```

#### Plugins

- List available plugins:
```bash
praxis plugin list
```

- Show plugin details:
```bash
praxis plugin info <plugin-name>
```

- Run a plugin directly:
```bash
# Basic plugin execution
praxis plugin run <plugin-name> --param key=value

# Run with file input
praxis plugin run content_summarize --param text=@input.txt

# Run with custom config
praxis plugin run web_scrape --param url="https://example.com"
```

### Available Plugins

This section details the plugins available for use in pipelines or direct execution via the CLI.

#### Source Plugins

These plugins primarily fetch or load initial content.

*   **`web_scrape`**:
    *   **Description**: Scrapes content from a web URL and extracts structured information
    *   **Requirements**: `url`
    *   **Outputs**: `transcript`, `transcript_path`, `metadata`, `metadata_path`, `output_dir`
    *   **CLI Example**: `pdm run praxis plugin run web_scrape -p url="https://example.com"`

#### Transform Plugins

These plugins modify or analyze content already in the pipeline context.

*   **`content_summarize`**:
    *   **Description**: Summarizes text content using AI to extract key points and themes
    *   **Requirements**: `text`
    *   **Outputs**: `summary`, `key_points`, `themes`, `metadata`
    *   **CLI Example**: `pdm run praxis plugin run content_summarize -p text=@input.txt`


## Setting up a Praxis Slack Integration

This section guides you through integrating Praxis with Slack to enable features like summarizing Slack messages, threads, or channel history using the `/analyze` slash command.

### Prerequisites

1.  **Praxis Backend Running:** Ensure your local Praxis backend server is operational.
2.  **Ngrok Account & CLI:** You'll need ngrok to expose your local Praxis instance to Slack.
    *   Install ngrok: [https://ngrok.com/download](https://ngrok.com/download)
    *   Authenticate ngrok: `ngrok config add-authtoken YOUR_NGROK_AUTH_TOKEN`

### Step 1: Configure Your Local Environment (`.env`)

Add the following essential variables to your `.env` file at the root of the `backend` project. Create the file if it doesn't exist.

```env
# .env

# Your Slack Bot Token (obtained in Step 3)
SLACK_BOT_TOKEN="xoxb-YOUR_SLACK_BOT_TOKEN"

# Allowed hosts for the FastAPI server
# Add your ngrok domain here after you start ngrok (see Step 2)
ALLOWED_HOSTS="localhost,127.0.0.1,your-ngrok-id.ngrok-free.app"
```
**Important:** Restart your Praxis backend server after making any changes to `.env` for them to take effect.

### Step 2: Expose Your Local Server with Ngrok

1.  Start the Praxis backend server (if not already running):
    ```bash
    pdm run dev
    ```
    (This typically runs on `http://localhost:8080`)

2.  In a new terminal, start ngrok to forward to your Praxis HTTP port (default 8080):
    ```bash
    ngrok http 8080
    ```

3.  Ngrok will provide a public "Forwarding" URL (e.g., `https://a8eb-72-224-36-154.ngrok-free.app`). **Note this URL.**

4.  **Crucial:** Update your `.env` file's `ALLOWED_HOSTS` to include this ngrok domain (e.g., `a8eb-72-224-36-154.ngrok-free.app`) and **restart your Praxis backend server.**

### Step 3: Create and Configure Your Slack App

1.  **Create a Slack App:**
    *   Go to [https://api.slack.com/apps](https://api.slack.com/apps) and click "Create New App".
    *   Choose "From an app manifest".
    *   Select your workspace.

2.  **Use the Manifest:**
    *   Copy the content of `slack-manifest.example.yaml` from the project root (or your current `slack-manifest.yml`).
    *   **Ensure the `request_url` for the `/analyze` command is correct:**
        *   Find the `features.slash_commands[0].url` field.
        *   Replace the placeholder with your actual ngrok forwarding URL, pointing to the Praxis webhook endpoint:
            ```yaml
            # ... (in your manifest content)
            features:
              slash_commands:
                - command: /analyze
                  url: https://YOUR_NGROK_ID.ngrok-free.app/api/webhooks/slack_thread_summary
                  description: "Summarize a Slack message/thread link or recent channel messages."
                  usage_hint: "[slack_message_link] | [message_count]"
                  should_escape: false
            # ...
            oauth_config:
              scopes:
                bot:
                  - commands
                  - chat:write
                  - chat:write.public
                  - channels:history
                  - groups:history
                  - im:history
                  - mpim:history
                  - users:read
            # ...
            ```
        *   The webhook endpoint used by the `SlackAdapter` is `/api/webhooks/slack_thread_summary`.
    *   Paste your modified manifest content into the Slack configuration window and click "Next".
    *   Review and "Create" the app.

3.  **Install App and Get Bot Token:**
    *   Once the app is created, navigate to "Install App" (under Settings) and install it to your workspace.
    *   After installation, go to "OAuth & Permissions" (under Features).
    *   Copy the "Bot User OAuth Token" (it starts with `xoxb-`).
    *   Add this token to your `.env` file as `SLACK_BOT_TOKEN` (see Step 1) and **restart your Praxis backend server.**

### Step 4: Required Bot Token Scopes

For the `/analyze` command to function fully (summarizing links, threads, and channel history), ensure your Slack App has the following **Bot Token Scopes** under "OAuth & Permissions":

*   `commands`: To register and use slash commands.
*   `chat:write`: To send messages back to Slack (e.g., the summary).
*   `channels:history`: To read message history from public channels the bot is a member of.
*   `groups:history`: To read message history from private channels the bot is a member of.
*   `im:history`: To read message history from direct messages with the bot (though less relevant for channel/thread summarization, good for general interaction).
*   `mpim:history`: To read message history from group direct messages the bot is a member of.
*   `users:read`: To fetch user information (like names) to make transcripts more readable.

If you update scopes, you might need to reinstall the app to your workspace.

### Step 5: Using the `/analyze` Command

Once set up, you can use the `/analyze` command in any public or private channel where the `@Praxis Bot` has been added:

1.  **Summarize a Specific Message or Thread:**
    *   Copy the link to any Slack message (click the `...` on a message and select "Copy link").
    *   In a channel, type: `/analyze <paste_the_slack_message_link_here>`
    *   Praxis will fetch the linked message and its full thread (if any) and provide a summary.

2.  **Summarize Recent Channel Messages:**
    *   To summarize the last 20 messages (default) from the current channel:
        ```
        /analyze
        ```
    *   To summarize a specific number of recent messages (e.g., the last 30):
        ```
        /analyze 30
        ```
        (The maximum is 1000, though very large numbers may be slow or hit other limits.)

**Note:** Slash commands cannot be invoked directly from a thread's reply box. Always use `/analyze` from the main channel message composer.

### Troubleshooting & Development Tips

*   **"Invalid host header" error from Praxis:**
    *   Your ngrok URL (e.g., `xxxx.ngrok-free.app`) is not in `ALLOWED_HOSTS` in `.env`, or the Praxis server wasn't restarted after updating `.env`.

*   **Slack command errors ("dispatch_failed", etc.):**
    *   Check the `request_url` for `/analyze` in your Slack App settings points to the correct ngrok URL + `/api/webhooks/slack_thread_summary`.
    *   Ensure ngrok is running and forwarding to your local Praxis server.
    *   Check Praxis backend logs (`logs/backend.log`) for errors when the command is used.

*   **No response or incorrect summary:**
    *   Verify `SLACK_BOT_TOKEN` is correct in `.env` and the Praxis server was restarted.
    *   Ensure the bot has been invited to the channel you're testing in.
    *   Check `logs/backend.log` for detailed logs from `SlackAdapter`, including API calls to Slack and transcript compilation.

*   **Test Pipeline Directly via CLI:**
    To isolate issues with the pipeline logic itself:
    ```bash
    pdm run praxis pipeline run web_scrape --param url="https://example.com" --debug
    ```

*   **Simulate Slack's Webhook Call (using `curl`):**
    ```bash
    # Simulate fetching last N messages (empty text)
    curl -X POST -H "Content-Type: application/x-www-form-urlencoded" \
    -d "channel_id=YOUR_TEST_CHANNEL_ID&response_url=https://webhook.site/YOUR_UNIQUE_ID&text=" \
    https://YOUR_NGROK_ID.ngrok-free.app/api/webhooks/slack_thread_summary

    # Simulate fetching a permalink
    curl -X POST -H "Content-Type: application/x-www-form-urlencoded" \
    -d "channel_id=YOUR_TEST_CHANNEL_ID&response_url=https://webhook.site/YOUR_UNIQUE_ID&text=https://YOUR_WORKSPACE.slack.com/archives/C_CHANNEL_ID/pTIMESTAMP" \
    https://YOUR_NGROK_ID.ngrok-free.app/api/webhooks/slack_thread_summary
    ```
    (Replace placeholders; use [webhook.site](https://webhook.site) for `response_url`.)

*   **Log Files:**
    `logs/backend.log` is your primary source for debugging Praxis-side issues.

---
## Contributing

1. Fork this repo and branch from `main`.
2. Add your changes.
3. Submit a PR with [conventional commit-style](https://www.conventionalcommits.org/en/v1.0.0/) titles.

### Slack Integration

Praxis can be integrated with Slack to run pipelines using slash commands.

#### `/analyze` Command

-   **Purpose**: Summarize Slack message threads or recent channel history.
-   **Usage**:
    -   `/analyze [link_to_slack_message]` - Summarizes the thread starting with the linked message.
    -   `/analyze [number_of_messages]` - Summarizes the last `[number_of_messages]` in the current channel.
    -   `/analyze` - Summarizes the last 20 messages in the current channel (default).
-   **Setup**:
    1.  Ensure your Praxis backend is running and accessible via ngrok (e.g., `https://YOUR_NGROK_URL.ngrok-free.app`).
    2.  Create a Slack App (see `slack-manifest.example.yaml` for details).
    3.  Add the `/analyze` command in your Slack App configuration, pointing its Request URL to `https://YOUR_NGROK_URL.ngrok-free.app/api/webhooks/slack_thread_summary`.
    4.  Required OAuth Scopes for Bot Token: `commands`, `chat:write`, `chat:write.public`, `channels:history`, `groups:history`, `im:history`, `mpim:history`, `users:read`.
    5.  Ensure `SLACK_BOT_TOKEN` is set in your `.env` file.

#### `/praxis-run` Command

-   **Purpose**: Execute any Praxis pipeline or plugin directly from Slack.
-   **Setup**:
    1.  Ensure your Praxis backend is running and accessible via ngrok.
    2.  Add the `/praxis-run` command in your Slack App configuration (see `slack-manifest.example.yaml`), pointing its Request URL to `https://YOUR_NGROK_URL.ngrok-free.app/api/webhooks/slack_praxis_command`.
    3.  Required OAuth Scopes for Bot Token (ensure these are included alongside any others):
        -   `commands` (to receive slash commands)
        -   `chat:write` (to post messages)
        -   `chat:write.public` (to post in public channels where the bot is added)

-   **Usage Syntax**:

    -   **Running Pipelines**:
        ```
        /praxis-run pipeline <pipeline_id> [param1=value1] [param2=value2] ...
        ```
        -   `<pipeline_id>`: The ID of the pipeline to run (e.g., `web_scrape`).
        -   `[param1=value1] ...`: Optional pipeline parameters. Each parameter should be a key-value pair.

        -   **Examples**:
            ```
            /praxis-run pipeline youtube_full_analysis video_url=https://www.youtube.com/watch?v=somevideo
            ```
            ```
            /praxis-run pipeline text_analysis transcript="This is the content to analyze."
            ```
            ```
            /praxis-run pipeline web_scrape url=https://example.com/article
            ```

    -   **Running Plugins**:
        ```
        /praxis-run plugin <plugin_id> [input_field1=value1] ... [config='{"key":"value"}']
        ```
        -   `<plugin_id>`: The ID of the plugin to run (e.g., `content_summarize`, `web_scrape`).
        -   `[input_field1=value1] ...`: Input parameters for the plugin.
        -   `[config='{json_string}']`: Optional configuration for the plugin. The value **must be a valid JSON string enclosed in single quotes**.

        -   **Examples**:
            ```
            /praxis-run plugin web_scrape url=https://example.com/another_article
            ```
            ```
            /praxis-run plugin content_summarize text="This is a long text to summarize." config='{"model": "gpt-4.1-nano", "max_themes": 3}'
            ```
            ```
            /praxis-run plugin data_extractor content="The ticket is P1 and assigned to Bob." config='{"extraction_schema": {"type": "object", "properties": {"priority": {"type": "string"}, "assignee": {"type": "string"}}}}'
            ```

-   **Important Notes**:
    -   The command will provide an immediate acknowledgement.
    -   The final result or any errors will be posted as a follow-up message in the channel.
    -   Parameter values containing spaces might cause parsing issues unless Slack's input field handles them as a single token or they are quoted in a way that `shlex` on the backend can interpret correctly (which is often not straightforward from the Slack UI directly for unquoted multi-word values).
    -   For plugin `config`, ensure the JSON is valid and correctly single-quoted.

#### `/praxis-list` Command

-   **Purpose**: List available Praxis pipelines or plugins.
-   **Usage Syntax**:
    ```
    /praxis-list pipelines
    /praxis-list plugins
    ```
-   **Output**: An ephemeral message listing the names and descriptions of available pipelines or plugins.

#### `/praxis-help` Command

-   **Purpose**: Get detailed help for a specific Praxis pipeline or plugin, including its parameters or input/config fields.
-   **Usage Syntax**:
    ```
    /praxis-help pipeline <pipeline_id>
    /praxis-help plugin <plugin_id>
    ```
    -   `<pipeline_id>`: The ID of the pipeline you want help for.
    -   `<plugin_id>`: The ID of the plugin you want help for.
-   **Output**: An ephemeral message detailing the specified pipeline (description, parameters with types and descriptions) or plugin (description, input fields with types and descriptions, config fields with types and descriptions).
    -   **Example**:
        ```
        /praxis-help pipeline web_scrape
        ```
        ```
        /praxis-help plugin content_summarize
        ```

#### `/praxis-agent` Command (New)

-   **Purpose**: Interact with the Praxis chat agent in a one-shot manner. This is similar to running `pdm run praxis -p "Your prompt"` from the command line.
-   **Setup**:
    1.  Ensure your Praxis backend is running and accessible via ngrok.
    2.  Ensure your Praxis MCP server is running (e.g., `pdm run mcp-dev`). The agent uses MCP tools to interact with the Praxis system.
    3.  Add the `/praxis-agent` command in your Slack App configuration (see `slack-manifest.example.yaml`), pointing its Request URL to `https://YOUR_NGROK_URL.ngrok-free.app/api/v1/slack/interactivity` (or your configured interactivity endpoint).
    4.  Ensure `SLACK_BOT_TOKEN` is set in your `.env` file.
    5.  Ensure `PRAXIS_MCP_URL` and `PRAXIS_MCP_TRANSPORT` are set in your `.env` file (or rely on their defaults in `src/config.py` if suitable).
    6.  Required OAuth Scopes for Bot Token (ensure these are included alongside any others):
        -   `commands` (to receive slash commands)
        -   `chat:write` (to post messages)
        -   (`chat:write.public` may be needed if you want responses in public channels where the bot is explicitly added, though this command typically uses `response_url` for ephemeral or in_channel replies based on context).

-   **Usage Syntax**:
    ```
    /praxis-agent <your prompt to the agent>
    ```
    -   `<your prompt to the agent>`: The full text of your question or instruction to the Praxis agent.

    -   **Examples**:
        ```
        /praxis-agent what pipelines are available?
        ```
        ```
        /praxis-agent run the web_scrape plugin with url=https://news.ycombinator.com and tell me the main headlines.
        ```
        ```
        /praxis-agent show me the task history for the last 3 tasks.
        ```

-   **Output**:
    -   An initial ephemeral acknowledgment will be sent.
    -   The agent's full response (or an error message) will be posted as a follow-up message in the channel (or ephemerally, depending on how the `response_url` is used by the adapter; currently configured for `in_channel`).

-   **Important Notes**:
    -   The agent will attempt to use available MCP tools to fulfill requests that involve interacting with Praxis functionalities (like listing pipelines, running plugins, etc.).
    -   The response might be long. Slack has message length limits, and the current implementation truncates very long responses.

## Environment Variables