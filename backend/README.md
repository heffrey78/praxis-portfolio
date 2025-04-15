# Praxis - BACKEND API

![Backend Tests](https://github.com/avcompressiontoolkit/src/actions/workflows/backend-tests.yml/badge.svg)

Praxis is a flexible, pipeline-based system for processing Directed Acyclic Graphs (DAG) content. It supports parallel execution, multiple content types, and plugin-based extensibility.

## Features

- **Pipeline-Based Processing**: Define complex workflows using YAML configurations
- **Parallel Execution**: Automatically parallelize independent processing steps
- **Plugin System**: Easily extend functionality with custom plugins
- **Artifact Management**: Organized storage of processing outputs
- **Progress Tracking**: Real-time status updates for pipeline execution

## Installation

This project uses PDM or Poetry for dependency management:


## CLI Usage

Make sure to install the cli for dev mode
```bash
pdm install --dev 
```

### Using Poetry

Run commands directly using `poetry run`:
```bash
pdm run praxis --help
pdm run praxis pipeline list
pdm run praxis pipeline run <pipeline-id> [parameters]
```

### Using PDM (Project Dependency Manager)

The project also supports PDM for dependency management:

1. Install PDM if not already installed:
   ```bash
   pdm --version
   ```

2. Run praxis commands using PDM:
   ```bash
   pdm run praxis --help
   pdm run praxis pipeline list
   pdm run praxis pipeline run <pipeline-id> --param "<param-name>=<value>"
   ```

### Available Commands

#### Pipelines

- Show help and available commands:
```bash
praxis --help
```

- List available pipelines:
```bash
praxis pipeline list
```

- Show pipeline details:
```bash
praxis pipeline show <pipeline-id>
```

- Run a pipeline:
```bash
praxis pipeline run <pipeline-id> [parameters]
```
  Example:
```bash
praxis pipeline run youtube_transcribe --param "video_url=https://www.youtube.com/watch?v=dQw4w9WgXcQ"
```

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
    *   **Outputs**: `transcript`, `timestamped_text`, `segments`, `transcript_path`, `segments_path`, `metadata`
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
    *   **CLI Example**: `pdm run praxis plugin run data_extractor -p content=@input.txt -c config.json` (where `config.json` contains the `extraction_schema`)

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

#### Dynamic Pipeline Generation

- Generate a pipeline:
```bash
praxis dynamic generate --input video_url --output transcript
```

- List available transformations:
```bash
praxis dynamic list-transforms
```

- Show transformation details:
```bash
praxis dynamic show-transform <transform-id>
```

### Pipeline Definitions

Pipelines are defined in YAML files under `pipelines/`. Example:

```yaml
id: youtube_basic
name: Basic YouTube Pipeline
description: Downloads and processes a YouTube video
params:
  - name: video_url
    type: string
    required: true
steps:
  - name: download
    plugin: video_download
    depends_on: []
  - name: transcribe
    plugin: audio_transcribe
    depends_on: [download]
```

## API Server

Praxis includes a FastAPI-based REST API server for programmatic access to all functionality.

### Starting the API Server

Use the following command to start the development server:

```bash
pdm run dev
```

This will start the server at `http://localhost:8080` with hot reloading enabled.

### API Documentation

Praxis provides comprehensive API documentation through multiple endpoints:

- **OpenAPI UI (Swagger)**: `http://localhost:8080/docs`
  - Interactive documentation for testing the API endpoints

- **ReDoc**: `http://localhost:8080/redoc`
  - Alternative documentation with a more readable format

- **OpenAPI Schema**: `http://localhost:8080/openapi.json`
  - Raw OpenAPI specification in JSON format

- **GraphQL Playground**: `http://localhost:8080/graphql`
  - Interactive GraphQL interface for testing GraphQL queries

### Key API Endpoints

- **List Pipelines**: `GET /api/v1/pipelines`
- **Get Pipeline Definition**: `GET /api/v1/pipelines/{pipeline_id}`
- **Run Pipeline**: `POST /api/v1/pipelines/run`
- **Get Pipeline Status**: `GET /api/v1/pipelines/status/{task_id}`
- **Get Pipeline Results**: `GET /api/v1/pipelines/results/{task_id}`
- **Get Pipeline Artifact**: `GET /api/v1/pipelines/artifacts/{task_id}/{artifact_path}`
- **Chat Completions**: `POST /api/v1/chat/completions`
- **Health Check**: `GET /health`

## Development

### Project Structure

```
backend/
├── src/
│   ├── plugins/      # Plugin implementations
│   ├── pipelines/    # Pipeline definitions
│   ├── cli.py        # CLI implementation
│   └── core/         # Core components
├── tests/            # Test suite
└── docs/            # Documentation
```

### Running Tests

1. Run all tests:
   ```bash
   poetry run pytest
   ```

2. Run specific test file:
   ```bash
   poetry run pytest src/tests/test_file.py
   ```

3. Run with coverage:
   ```bash
   poetry run pytest --cov=praxis
   ```

### Adding New Plugins

1. Create a new plugin class in `src/plugins/`:
   ```python
   from ..plugin_base import PluginBase
   
   class MyPlugin(PluginBase):
       async def run(self, context: PipelineContext) -> None:
           # Implementation
   ```

2. Register in `src/plugins/__init__.py`:
   ```python
   from .my_plugin import MyPlugin
   
   PLUGINS = {
       "my_plugin": MyPlugin
   }
   ```

### Adding New Pipelines

1. Create a new YAML file in `pipelines/`:
   ```yaml
   id: my_pipeline
   name: My Pipeline
   description: Description
   params:
     - name: param1
       type: string
       required: true
   steps:
     - name: step1
       plugin: my_plugin
       depends_on: []
   ```

## Artifacts

Processing artifacts are organized by task:
```
artifacts/
├── <task_id>/
│   ├── task_metadata.json
│   └── outputs/
└── task_history.json
```

## Error Handling

- Failed steps are retried up to 3 times
- Critical steps failing will stop the pipeline
- Non-critical steps failing will continue execution
- All errors are logged with stack traces

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Submit a pull request

## License

[License details here] 