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

1. Install Poetry:
   ```bash
   curl -sSL https://install.python-poetry.org | python3 -
   ```

2. Clone and setup:
   ```bash
   git clone <repository-url>
   cd src/backend
   poetry env use python3.10
   poetry install
   poetry env
   ```

   To enter into a poetry shell:
   ```bash
   source $(poetry env info --path)/bin/activate
   ```

## CLI Usage

### Using Poetry

Run commands directly using `poetry run`:
```bash
poetry run praxis --help
poetry run praxis pipeline list
poetry run praxis pipeline run <pipeline-id> [parameters]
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
       async def run(self, context: PraxisContext) -> None:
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