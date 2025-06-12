# Praxis - BACKEND API

![Backend Tests](https://github.com/praxis-ai-toolkit/src/actions/workflows/backend-tests.yml/badge.svg)

Praxis is a flexible, pipeline-based system for executing graphs. It supports parallel execution, multiple content types, and plugin-based extensibility.

## Features

- **Pipeline-Based Processing**: Define complex workflows using YAML configurations
- **Parallel Execution**: Automatically parallelize independent processing steps
- **Plugin System**: Easily extend functionality with custom plugins
- **Artifact Management**: Organized storage of processing outputs
- **Progress Tracking**: Real-time status updates for pipeline execution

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
| `commit_message_generation`  | Pipeline for generating, editing, and confirming git commit messages | _None_                     | `praxis pipeline run commit_message_generation`                                  |
| `conditional_ticket_routing` | Extracts data (priority) from text and routes based on a condition | `ticket_description`        | `praxis pipeline run conditional_ticket_routing --param "ticket_description=..."`|
| `documentation_update_pipeline` | Updates documentation based on git changes     | _None_                     | `praxis pipeline run documentation_update_pipeline`                              |
| `local_audio_analysis`       | Analyzes local audio files                       | `file_path`                | `praxis pipeline run local_audio_analysis --param "file_path=path/to/audio.mp3"` |
| `local_video_full_analysis`  | Analyzes local video files                       | `file_path`                | `praxis pipeline run local_video_full_analysis --param "file_path=path/to/video.mp4"` |
| `local_video_transcribe`     | Transcribes local video files                    | `file_path`                | `praxis pipeline run local_video_transcribe --param "file_path=path/to/video.mp4"` |
| `madlibs_interactive`        | Guides user through a Madlibs story creation     | `template_path`            | `praxis pipeline run madlibs_interactive --param "template_path=template.txt"`   |
| `pdf_full_analysis`          | Comprehensive analysis for PDF documents         | `file_path`                | `praxis pipeline run pdf_full_analysis --param "file_path=document.pdf"`         |
| `rss_feed_analysis`          | Processes and analyzes multiple RSS feeds        | `feed_urls`                | `praxis pipeline run rss_feed_analysis --param "feed_urls=url1,url2"`            |
| `rss_feed_basic`             | Basic processing of RSS feeds                    | `feed_urls`                | `praxis pipeline run rss_feed_basic --param "feed_urls=url1,url2"`               |
| `text_analysis`              | NLP analysis pipeline including categorization   | `transcript`               | `praxis pipeline run text_analysis --param "transcript=..."`                     |
| `transcript_full_analysis`   | Full analysis for transcripts                    | `file_path`                | `praxis pipeline run transcript_full_analysis --param "file_path=transcript.txt"`|
| `url_processor`              | Extracts URLs from text, scrapes, summarizes     | `text_input`               | `praxis pipeline run url_processor --param "text_input=Check out https://..."`   |
| `web_scrape`                 | Scrapes and analyzes web content                 | `url`                      | `praxis pipeline run web_scrape --param "url=https://example.com"`               |
| `youtube_analysis`           | Analyzes YouTube videos                         | `video_url`                | `praxis pipeline run youtube_analysis --param "video_url=https://..."`           |
| `youtube_basic`              | Downloads YouTube videos                        | `video_url`                | `praxis pipeline run youtube_basic --param "video_url=https://..."`              |
| `youtube_batch_analysis`     | Processes multiple YouTube videos               | `video_urls`               | `praxis pipeline run youtube_batch_analysis --param "video_urls=url1,url2"`      |
| `youtube_full_analysis`      | Full analysis for YouTube videos                | `video_url`                | `praxis pipeline run youtube_full_analysis --param "video_url=https://..."`      |
| `youtube_transcribe`         | Transcribes YouTube videos                      | `video_url`                | `praxis pipeline run youtube_transcribe --param "video_url=https://..."`         |
| `youtube_with_audio`         | Downloads YouTube videos and extracts audio     | `video_url`                | `praxis pipeline run youtube_with_audio --param "video_url=https://..."`         |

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
praxis plugin run audio_transcribe --param audio_path=input.mp3 --config config.json
```

### Available Plugins

This section details the plugins available for use in pipelines or direct execution via the CLI.

#### Source Plugins

These plugins primarily fetch or load initial content.

*   **`audio_extract`**:
    *   **Description**: Plugin for extracting audio from video files.
    *   **Requirements**: `video_path` (Path to video file)
    *   **Outputs**: `audio_path` (Path to extracted audio file), `metadata` (Extraction metadata)
    *   **CLI Example**: `pdm run praxis plugin run audio_extract -p video_path=input.mp4`

*   **`audio_open`**:
    *   **Description**: Plugin for opening local audio files. Copies the file to the artifact directory and optionally validates it.
    *   **Requirements**: `file_path` (Path to local audio file)
    *   **Outputs**: `audio_path` (Path to copied audio file), `audio_metadata` (Audio metadata)
    *   **CLI Example**: `pdm run praxis plugin run audio_open -p file_path=path/to/my_audio.mp3`

*   **`audio_transcribe`**:
    *   **Description**: Plugin for transcribing audio files using Whisper.
    *   **Requirements**: `audio_path` (Path to audio file)
    *   **Outputs**: `transcript`, `timestamped_transcript`, `segments`, `transcript_path`, `segments_path`, `metadata`
    *   **CLI Example**: `pdm run praxis plugin run audio_transcribe -p audio_path=input.mp3 -c '{"model": "base"}'`

*   **`pdf_to_markdown`**:
    *   **Description**: Plugin for converting PDF documents to Markdown format. Extracts text and images.
    *   **Requirements**: `file_path` (Path to PDF file)
    *   **Outputs**: `text` (Markdown text), `metadata` (PDF metadata)
    *   **CLI Example**: `pdm run praxis plugin run pdf_to_markdown -p file_path=document.pdf`

*   **`video_download`**:
    *   **Description**: Plugin for downloading videos from YouTube or other supported platforms using yt-dlp.
    *   **Requirements**: `video_url` (URL of the video)
    *   **Outputs**: `video_path` (Path to downloaded video), `video_metadata` (Video metadata)
    *   **CLI Example**: `pdm run praxis plugin run video_download -p video_url="https://youtube.com/watch?v=..."`

*   **`video_open`**:
    *   **Description**: [Description needed - Likely opens local video files, similar to audio_open]
    *   **Requirements**: `file_path`
    *   **Outputs**: `video_path`, `video_metadata`
    *   **CLI Example**: `pdm run praxis plugin run video_open -p file_path=path/to/my_video.mp4`

*   **`web_scrape`**:
    *   **Description**: [Description needed - Scrapes content from a web URL]
    *   **Requirements**: `url`
    *   **Outputs**: `transcript`, `transcript_path`, `metadata`, `metadata_path`, `output_dir`
    *   **CLI Example**: `pdm run praxis plugin run web_scrape -p url="https://example.com"`

*   **`load_transcript`**:
    *   **Description**: [Description needed - Loads a transcript from a file]
    *   **Requirements**: `file_path`
    *   **Outputs**: `transcript`, `transcript_path`
    *   **CLI Example**: `pdm run praxis plugin run load_transcript -p file_path=transcript.txt`

*   **`multi_feed_reader`**:
    *   **Description**: [Description needed - Reads and processes multiple RSS feeds]
    *   **Requirements**: `feed_urls` (List)
    *   **Outputs**: `feed_items`, `feed_metadata`, `text`
    *   **CLI Example**: `pdm run praxis plugin run multi_feed_reader -p feed_urls='["url1", "url2"]'`

*   **`multi_video_download`**:
    *   **Description**: [Description needed - Downloads multiple videos]
    *   **Requirements**: `urls` (List)
    *   **Outputs**: `video_paths` (List), `video_metadata` (List)
    *   **CLI Example**: `pdm run praxis plugin run multi_video_download -p urls='["url1", "url2"]'`


#### Transform Plugins

These plugins modify or analyze content already in the pipeline context.

*   **`chapter_detect`**:
    *   **Description**: [Description needed - Detects chapters in a transcript]
    *   **Requirements**: `transcript`
    *   **Outputs**: `chapters`
    *   **CLI Example**: `pdm run praxis plugin run chapter_detect -p transcript=@transcript.txt`

*   **`content_overview`**:
    *   **Description**: [Description needed - Generates a high-level overview from a transcript]
    *   **Requirements**: `transcript`
    *   **Outputs**: `overview`
    *   **CLI Example**: `pdm run praxis plugin run content_overview -p transcript=@transcript.txt`

*   **`content_qa`**:
    *   **Description**: [Description needed - Generates Question/Answer pairs from a transcript, potentially using chapters]
    *   **Requirements**: `transcript`, `chapters`
    *   **Outputs**: `qa_pairs`
    *   **CLI Example**: `pdm run praxis plugin run content_qa -p transcript=@transcript.txt -p chapters=@chapters.json`

*   **`content_summarize`**:
    *   **Description**: [Description needed - Summarizes text content]
    *   **Requirements**: `text`
    *   **Outputs**: `summary`, `key_points`, `themes`, `metadata`
    *   **CLI Example**: `pdm run praxis plugin run content_summarize -p text=@input.txt`

*   **`data_extractor`**:
    *   **Description**: Extracts structured data from text using an AI provider based on a JSON schema.
    *   **Requirements**: `content` OR `transcript` OR `article_text`
    *   **Outputs**: `extracted_data`, `artifact_path`
    *   **CLI Examples**:
        *   Using a config file:
            ```bash
            pdm run praxis plugin run data_extractor -p content=@input.txt -c config.json
            ```
            (where `config.json` contains the `extraction_schema`)
        *   Extracting ticket details with inline config:
            ```bash
            pdm run praxis plugin run data_extractor -p content="The ticket is high priority and assigned to Alice." -c '{"extraction_schema": {"type": "object", "properties": {"priority": {"type": "string", "enum": ["High", "Medium", "Low"]}, "assignee": {"type": "string"}}, "required": ["priority"]}, "provider_config": {"model": "gpt-4o"}, "output_context_key": "extracted_data"}'
            ```
        *   Extracting event details with inline config (note escaped quotes):
            ```bash
            pdm run praxis plugin run data_extractor -p content="Join us for the Annual Tech Summit on July 25th, 2024 at the Grand Conference Center. Keynote by Dr. Evelyn Reed. Get tickets at events.example.com." -c "{\"extraction_schema\": {\"type\": \"object\", \"properties\": {\"event_name\": {\"type\": \"string\", \"description\": \"The official name of the event\"}, \"event_date\": {\"type\": \"string\", \"description\": \"The date of the event (e.g., 'July 25th, 2024')\"}, \"location\": {\"type\": \"string\", \"description\": \"The venue or location of the event\"}, \"keynote_speaker\": {\"type\": \"string\", \"description\": \"The name of the keynote speaker (if mentioned)\"}, \"registration_url\": {\"type\": \"string\", \"format\": \"uri\", \"description\": \"The URL for event registration or tickets\"}}, \"required\": [\"event_name\", \"event_date\", \"location\"]}, \"provider_config\": {\"model\": \"gpt-4o\"}, \"output_context_key\": \"event_details\"}"
            ```

*   **`text_categorizer`**:
    *   **Description**: [Description needed - Categorizes text content]
    *   **Requirements**: `transcript`
    *   **Outputs**: `text_categories`, `category_confidence_scores`
    *   **CLI Example**: `pdm run praxis plugin run text_categorizer -p transcript=@transcript.txt`

*   **`transcripts_merge`**:
    *   **Description**: [Description needed - Merges multiple partial transcript files/data]
    *   **Requirements**: `partial_transcripts`
    *   **Outputs**: `transcript`, `transcript_path`, `merge_metadata`
    *   **CLI Example**: `pdm run praxis plugin run transcripts_merge -p partial_transcripts='["t1.txt", "t2.json"]'` (Note: Exact parameter format might differ)

*   **`multi_audio_extract`**:
    *   **Description**: [Description needed - Extracts audio from multiple video files]
    *   **Requirements**: `video_paths` (List)
    *   **Outputs**: `audio_paths` (List), `audio_metadata` (List)
    *   **CLI Example**: `pdm run praxis plugin run multi_audio_extract -p video_paths='["v1.mp4", "v2.mp4"]'`

*   **`multi_audio_transcribe`**:
    *   **Description**: [Description needed - Transcribes multiple audio files]
    *   **Requirements**: `audio_files` (List)
    *   **Outputs**: `transcripts` (List), `metadata` (List)
    *   **CLI Example**: `pdm run praxis plugin run multi_audio_transcribe -p audio_files='["a1.mp3", "a2.wav"]'`

*   **`vector_store`**:
    *   **Description**: [Description needed - Creates vector embeddings and stores them, likely in Milvus]
    *   **Requirements**: `text`
    *   **Outputs**: `collection_name`, `chunk_count`, `vector_count`, `artifact_path`
    *   **CLI Example**: `pdm run praxis plugin run vector_store -p text=@input.txt -c '{"collection_name": "my_docs"}'`


#### Flow Control Plugins

*   **`condition_if`**:
    *   **Description**: Evaluates one or more conditions based on context data to control pipeline branching. Supports AND/OR combinations. Downstream steps depend on `step_name.true` or `step_name.false`.
    *   **Requirements**: Reads arbitrary paths from context based on config.
    *   **Outputs**: `condition_result` (boolean result added to context).
    *   **Config**: See example below.
    *   **CLI Example**: `pdm run praxis plugin run condition_if -p test_data='{"person": {"age": 30}}' -c config.json` (where `config.json` defines conditions like checking `person.age`)
    *   **Config Example (`config.json` or YAML `config:` block):**
      ```json
      {
        "combine_with": "AND",
        "conditions": [
          {
            "input_value_path": "person.age",
            "operator": "greater_than",
            "comparison_value": 25
          },
          {
            "input_value_path": "person.city",
            "operator": "exists"
          }
        ]
      }
      ```

#### Other Plugins (Interaction, Flow, etc.)

*   **`code_structure`**:
    *   **Description**: [Description needed - Analyzes code structure and generates UML/JSON]
    *   **Requirements**: `root_dir`, `output_dir`
    *   **Outputs**: `uml_file`, `json_file`
    *   **CLI Example**: `pdm run praxis plugin run code_structure -p root_dir=./src -p output_dir=./docs/generated`

*   **`commit_confirmation`**:
    *   **Description**: [Description needed - Likely interacts with user/git for commit confirmation]
    *   **Requirements**: `commit_message`
    *   **Outputs**: `commit_confirmed`, `commit_result`
    *   **CLI Example**: `pdm run praxis plugin run commit_confirmation -p commit_message="feat: example"`

*   **`commit_message_generation`**:
    *   **Description**: [Description needed - Generates a commit message based on git diff]
    *   **Requirements**: `git_diff`
    *   **Outputs**: `commit_message`
    *   **CLI Example**: `pdm run praxis plugin run commit_message_generation -p git_diff=@changes.diff`

*   **`display_message`**:
    *   **Description**: [Description needed - Displays a message during pipeline execution]
    *   **Requirements**: None
    *   **Outputs**: None
    *   **CLI Example**: `pdm run praxis plugin run display_message -c '{"message": "Step Complete!"}'`

*   **`documentation_updater`**:
    *   **Description**: [Description needed - Updates documentation based on git diff]
    *   **Requirements**: `git_diff`
    *   **Outputs**: `documentation_updated`
    *   **CLI Example**: `pdm run praxis plugin run documentation_updater -p git_diff=@changes.diff`

*   **`git_diff_handling`**:
    *   **Description**: [Description needed - Gets the staged git diff]
    *   **Requirements**: None
    *   **Outputs**: `git_diff`
    *   **CLI Example**: `pdm run praxis plugin run git_diff_handling`

*   **`interactive_prompt`**:
    *   **Description**: [Description needed - Prompts the user for input during pipeline execution]
    *   **Requirements**: `current_question`
    *   **Outputs**: `user_response`
    *   **CLI Example**: `pdm run praxis plugin run interactive_prompt -p current_question="Proceed?"`

*   **`loop_controller`**:
    *   **Description**: [Description needed - Controls looping within a pipeline (likely used internally)]
    *   **Requirements**: None
    *   **Outputs**: `loop_completed`, `loop_iterations`
    *   **CLI Example**: (Likely not intended for direct CLI use)

*   **`madlibs_generator`**:
    *   **Description**: [Description needed - Generates a story from a template and answers]
    *   **Requirements**: `template`, `answers`
    *   **Outputs**: `story_text`, `story_path`
    *   **CLI Example**: `pdm run praxis plugin run madlibs_generator -p template=@template.txt -p answers='{"noun": "dog", "verb": "ran"}'`

*   **`madlibs_processor`**:
    *   **Description**: [Description needed - Processes a madlibs template, asking questions]
    *   **Requirements**: `template_path`
    *   **Outputs**: `remaining_questions`, `current_question`, `answers`, `question_index`, `total_questions`
    *   **CLI Example**: `pdm run praxis plugin run madlibs_processor -p template_path=template.txt`

*   **`nano_editor`**:
    *   **Description**: [Description needed - Opens nano editor, likely for commit messages]
    *   **Requirements**: `commit_message` (initial content)
    *   **Outputs**: None (modifies file via editor)
    *   **CLI Example**: `pdm run praxis plugin run nano_editor -p commit_message=@COMMIT_EDITMSG`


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
    To isolate issues with the summarization logic itself:
    ```bash
    pdm run praxis pipeline run slack_thread_summary --param transcript="This is a test transcript for the pipeline." --debug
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
        -   `<pipeline_id>`: The ID of the pipeline to run (e.g., `text_analysis`, `youtube_full_analysis`).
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
            /praxis-run plugin content_summarize text="This is a long text to summarize." config='{"model": "gpt-4o-mini", "max_themes": 3}'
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
        /praxis-help pipeline youtube_full_analysis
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
        /praxis-agent what pipelines are available that can process YouTube videos?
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