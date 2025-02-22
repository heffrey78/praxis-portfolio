# Praxis - BACKEND API

![Backend Tests](https://github.com/avcompressiontoolkit/src/actions/workflows/backend-tests.yml/badge.svg)

Praxis is a flexible, pipeline-based system for processing audio and video content. It supports parallel execution, multiple content types, and plugin-based extensibility.

## Features

- **Pipeline-Based Processing**: Define complex workflows using YAML configurations
- **Parallel Execution**: Automatically parallelize independent processing steps
- **Plugin System**: Easily extend functionality with custom plugins
- **Artifact Management**: Organized storage of processing outputs
- **Progress Tracking**: Real-time status updates for pipeline execution

## Installation

This project uses Poetry for dependency management:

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

There are two ways to run Praxis commands:

### Option 1: Using Poetry Run (Recommended for Quick Commands)

Run commands directly using `poetry run`:
```bash
poetry run python -m praxis --help
poetry run python -m praxis pipeline list
poetry run python -m praxis pipeline run <pipeline-id> [parameters]
```

### Option 2: Using Poetry Shell (Recommended for Development)

1. Activate the poetry shell:
   ```bash
   source $(poetry env info --path)/bin/activate
   ```
   Your prompt should now show the virtual environment name, e.g. `(praxis-py3.11)`

2. Run commands directly:
   ```bash
   praxis --help
   praxis pipeline list
   praxis pipeline run <pipeline-id> [parameters]
   ```

3. When finished, exit the shell:
   ```bash
   deactivate
   ```

### Available Commands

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
  praxis pipeline run youtube_basic --video_url="https://www.youtube.com/watch?v=..."
  ```

- View task history:
  ```bash
  praxis pipeline history
  ```

- Export task artifacts:
  ```bash
  # Interactive mode (will prompt for task, destination, and format)
  praxis pipeline export

  # Export specific task as directory
  praxis pipeline export <task-id> --dest /path/to/destination

  # Export specific task as zip archive
  praxis pipeline export <task-id> --dest /path/to/destination --zip

  # Note: task-id can be the full UUID or just the first 8 characters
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