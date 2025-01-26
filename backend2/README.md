# AVCT - AudioVideo Compression Toolkit

![Backend Tests](https://github.com/avcompressiontoolkit/avct/actions/workflows/backend-tests.yml/badge.svg)

AVCT is a flexible, pipeline-based system for processing audio and video content. It supports parallel execution, multiple content types, and plugin-based extensibility.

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
   cd avct/backend2
   poetry install
   poetry shell
   ```

## Usage

### CLI Commands

1. Run a pipeline:
   ```bash
   avct pipeline <pipeline-id> [parameters]
   ```
   Example:
   ```bash
   avct pipeline youtube_basic --video_url="https://www.youtube.com/watch?v=..."
   ```

2. List available pipelines:
   ```bash
   avct list
   ```

3. Show pipeline details:
   ```bash
   avct show <pipeline-id>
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
backend2/
├── avct/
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
   poetry run pytest avct/tests/test_file.py
   ```

3. Run with coverage:
   ```bash
   poetry run pytest --cov=avct
   ```

### Adding New Plugins

1. Create a new plugin class in `avct/plugins/`:
   ```python
   from ..plugin_base import PluginBase
   
   class MyPlugin(PluginBase):
       async def run(self, context: AVCTContext) -> None:
           # Implementation
   ```

2. Register in `avct/plugins/__init__.py`:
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