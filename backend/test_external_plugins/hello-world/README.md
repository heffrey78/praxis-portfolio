# Hello-World Plugin

A Praxis plugin for hello-world

## Overview

This plugin provides [describe what your plugin does].

## Installation

This plugin is automatically discovered when placed in the Praxis plugins directory.

## Usage

### In a Pipeline

```yaml
steps:
  - name: hello_world_step
    plugin: hello_world
    config:
      mode: default
      verbose: true
    connections:
      - from: previous_step.output
        to: data
```

### CLI Testing

```bash
# Run the plugin with sample data
praxis plugin run hello_world --param data=@input.json

# Run with custom configuration
praxis plugin run hello_world --param data=@input.json --config '{"mode": "advanced"}'
```

## Configuration

The plugin accepts the following configuration options:

- `mode` (str): Processing mode (default: "default")
- `verbose` (bool): Enable verbose logging (default: false)
- `timeout` (float): Operation timeout in seconds (default: 30.0)

## Input/Output

### Input
- `data` (Any): Input data to process
- `options` (Dict[str, Any]): Processing options

### Output
- `result` (Any): Processed result
- `metadata` (Dict[str, Any]): Processing metadata
- `success` (bool): Whether processing was successful
- `error_message` (Optional[str]): Error message if processing failed

## Development

### Running Tests

```bash
pdm run pytest tests/plugins/test_external_plugins/hello-world/
```

### Hot Reload Development

```bash
praxis plugin dev hello_world
```

## License

MIT
