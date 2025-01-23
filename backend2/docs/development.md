# Development Guide

This document provides guidelines and best practices for implementing and extending the **Next-Gen AVCT Pipeline Architecture**, based on the skeleton code provided.

## Table of Contents

1. [Overview](#overview)
2. [Project Structure](#project-structure)
3. [Core Components](#core-components)
4. [Implementation Steps](#implementation-steps)
5. [Adding or Modifying Plugins](#adding-or-modifying-plugins)
6. [Parallel Execution & DAG Details](#parallel-execution--dag-details)
7. [Testing Strategy](#testing-strategy)
8. [References](#references)
9. [Plugin Development Guidelines](#plugin-development-guidelines)

## Overview

The **Next-Gen AVCT Pipeline Architecture** uses a DAG-based orchestrator to run modular processing steps (plugins) in a flexible, parallelizable manner. Each plugin handles a single responsibility (e.g., downloading a video, extracting audio, summarizing text) and declares any prerequisites. The **PipelineOrchestrator** reads a YAML or JSON pipeline definition, then uses **DAGExecutor** to schedule and run these plugins based on their dependencies.

### Goals

- **Modularity**: Each step (plugin) is independently testable and replaceable
- **Parallelization**: Steps that do not depend on each other can run simultaneously
- **Configuration as Code**: Pipeline definitions are stored in human-readable files
- **Simplicity**: Keep code readable and composable; avoid deep inheritance trees

## Project Structure

Below is a suggested layout, which the provided skeleton code follows:

```
avct/
├── orchestrator.py
├── pipeline_definition.py
├── step_config.py
├── plugin_base.py
├── context.py
├── dag_executor.py
├── step_registry.py
├── openai_client.py
└── plugins/
    ├── video_downloader.py
    ├── audio_extractor.py
    ├── transcribe.py
    ├── summarizer.py
    └── qa.py
```

### Key Components

1. **orchestrator.py**: Defines `PipelineOrchestrator`, the main entry point for running a pipeline
2. **pipeline_definition.py**: Contains `PipelineDefinition`, a container for the pipeline's ID and step list
3. **step_config.py**: Holds `StepConfig`, which indicates each step's name, plugin, and dependencies
4. **plugin_base.py**: Abstract class `PluginBase` that all plugins must extend
5. **context.py**: Defines `AVCTContext`, a shared data container for pipeline execution
6. **dag_executor.py**: The `DAGExecutor` runs steps in a directed acyclic graph order, allowing parallel execution
7. **step_registry.py**: A simple registry that maps plugin names to plugin classes
8. **openai_client.py**: Contains `OpenAIClient` or other ML/LLM client logic
9. **plugins/**: A directory of individual plugin modules (one plugin per file)

## Core Components

### PipelineOrchestrator
- Public method `runPipeline(context, pipelineId)` is the main interface
- Loads pipeline definitions, resolves them, and delegates to `DAGExecutor`

### PipelineDefinition
- Stores `id` and a list of `StepConfig`
- Could be built from a YAML/JSON file that enumerates each step's `name`, `plugin`, and `depends_on`

### StepConfig
- Minimal structure: `name: str`, `plugin: str`, `depends_on: list[str]`

### PluginBase
- Abstract base with `run(context)` method
- May have optional `requirements` or `outputs` lists for clarity

### AVCTContext
- Shared object/dict that plugins read from and write to
- Could store file paths, transcripts, partial results, etc.

### DAGExecutor
- Runs steps in topological order based on dependencies
- Implements parallel scheduling if desired (e.g., using `asyncio` or `concurrent.futures`)

### StepRegistry
- Holds mappings of plugin name → plugin class
- `getPlugin(pluginName)` instantiates that class

### Plugins
- E.g., `VideoDownloaderPlugin`, `AudioExtractorPlugin`, etc. Each focuses on one task

## Implementation Steps

Below is a recommended approach for implementing the architecture in **incremental** and **testable** fashion:

1. **Configure the Registry**

```python
registry = StepRegistry()
registry.register_plugin("video_downloader", VideoDownloaderPlugin)
registry.register_plugin("audio_extractor", AudioExtractorPlugin)
```

2. **Load a Pipeline**
   - In `orchestrator.py`, implement `_loadPipelineConfig(yamlPath: str)` to parse a YAML (or JSON) file
   - Create a `PipelineDefinition` where each entry translates to a `StepConfig`

3. **Resolve & Schedule**
   - Implement `_resolveDependencies(...)` if needed, or do it directly in `DAGExecutor`
   - `_scheduleStepsInDAG(definition)` calls `DAGExecutor.executeDAG(definition.steps, registry, context)`

4. **Implement executeDAG**
   - Build a graph from `StepConfig.depends_on`
   - Identify steps with no dependencies and run them first
   - Mark them complete when done; any steps now unblocked can run, possibly in parallel

5. **Plugin Logic**

```python
def run(self, context):
    url = context["video_url"]
    # Download logic...
    context["video_path"] = "downloaded_file.mp4"
```

6. **Parallel Execution (Optional)**
   - If concurrency is desired, wrap each step execution in a thread pool or `asyncio.Task`
   - Ensure no race conditions by carefully handling context writes

7. **Testing**
   - Use **unit tests** for each plugin
   - Use **integration tests** for a full pipeline run (or multiple pipelines)
   - Confirm parallel tasks do not block each other

## Adding or Modifying Plugins

1. Create a file in `plugins/` named after the new task (e.g., `pdf_extractor.py`)

2. Inherit from `PluginBase`:

```python
class PDFExtractorPlugin(PluginBase):
    def run(self, context):
        # do something...
        context["pdf_text"] = ...
```

3. Register it in `step_registry.py`:

```python
registry.register_plugin("pdf_extractor", PDFExtractorPlugin)
```

4. Add it to a pipeline definition:

```yaml
steps:
  - name: extract_pdf
    plugin: pdf_extractor
    depends_on: []
```

## Parallel Execution & DAG Details

- **Topological Sorting**: The DAGExecutor can gather "ready" steps (those whose dependencies are done) and run them in parallel using `threading` or `asyncio`
- **Thread Safety**: If concurrency is used, ensure each plugin either writes unique keys in `context` or use a concurrency-safe data structure
- **Convergence**: Steps that depend on multiple prior steps will only run after *all* those prior steps complete

## Testing Strategy

### Unit Tests (each plugin)
- Provide a `context` mock with needed inputs
- Call `plugin.run(context)`
- Verify expected outputs in `context`

### Integration Tests
- Create a sample pipeline config (YAML/JSON)
- Initialize a `PipelineOrchestrator`
- Pass a new `AVCTContext` with example data
- Run the pipeline
- Assert final context has correct artifacts

### Performance / Concurrency Tests
- If multiple steps can run in parallel, check that the system remains stable under load

## References

1. **Gary Bernhardt** – [Functional Core, Imperative Shell](https://www.youtube.com/watch?v=m0u5EbEpSgo)
2. **Martin Fowler** – [Patterns of Enterprise Application Architecture](https://martinfowler.com/books/eaa.html)
3. **Apache Airflow** – [Conceptual DAG Orchestration Patterns](https://airflow.apache.org/docs/apache-airflow/stable/)
4. **Python Packaging** – [Entry Points and Plugin Systems](https://packaging.python.org/en/latest/specifications/entry-points/)

## Plugin Development Guidelines

### Plugin Constructor Pattern

All plugins should follow this standardized constructor pattern:

```python
class MyPlugin(PluginBase):
    def __init__(
        self,
        openai_client=None,
        artifact_manager=None,
        config=None,
        # Plugin-specific parameters with defaults
        specific_param: str = "default",
        mock_mode: bool = False
    ):
        super().__init__(openai_client, artifact_manager, config)
        # Set instance variables from direct parameters first
        self.specific_param = specific_param
        self.mock_mode = mock_mode
        
        # Override from config if present
        if config:
            self.mock_mode = config.get("mock_mode", self.mock_mode)
            self.specific_param = config.get("specific_param", self.specific_param)
```

#### Constructor Guidelines

1. **Standard Dependencies**
   - Always accept `openai_client`, `artifact_manager`, and `config` as first parameters
   - Pass these to `super().__init__`
   - Make them optional with `None` as default

2. **Plugin-specific Parameters**
   - Add after standard dependencies
   - Provide sensible defaults
   - Use proper type hints
   - Include `mock_mode: bool = False` for testability

3. **Configuration Priority**
   - Direct constructor parameters take precedence as defaults
   - Config dict values override constructor parameters if present
   - Use `config.get()` with current instance value as default

4. **Type Safety**
   - Use type hints for all parameters
   - Document any special parameter requirements
   - Validate configuration values if needed

Example Usage:
```python
# Direct parameters
plugin = MyPlugin(specific_param="custom", mock_mode=True)

# Config dict override
config = {"specific_param": "from_config", "mock_mode": False}
plugin = MyPlugin(config=config, specific_param="default")  # Will use config values
```

### Functional Plugin Architecture

#### Core Principles

1. **Immutable Data Structures**
   - Use `@dataclass(frozen=True)` for configuration objects
   - Create new objects instead of modifying existing ones
   - Return new state rather than mutating in place

```python
@dataclass(frozen=True)
class PluginConfig:
    input_path: str
    output_dir: str
```

2. **Pure Functions for Core Logic**
   - Separate core logic into pure functions that don't rely on class state
   - Functions should have predictable outputs for given inputs
   - Avoid side effects within core logic functions

```python
def process_content(config: PluginConfig) -> ProcessResult:
    # Pure function that processes content
    return ProcessResult(output=processed_data)
```

3. **Explicit Context Updates**
   - Create a separate function for context updates
   - Return a dictionary of changes instead of modifying context directly
   - Document the expected context structure

```python
def update_context(result: ProcessResult) -> Dict[str, Any]:
    return {
        "output_path": result.output_path,
        "metadata": result.metadata
    }
```

4. **Error Handling and Logging**
   - Inherit from PluginBase for consistent logging
   - Use structured error types
   - Log errors at appropriate levels
   - Preserve error context

#### Plugin Structure

1. **Domain Types**
   ```python
   @dataclass(frozen=True)
   class PluginConfig:
       # Configuration parameters
   
   @dataclass
   class PluginResult:
       # Operation results
   ```

2. **Core Logic Functions**
   ```python
   def process_data(config: PluginConfig) -> PluginResult:
       # Pure function implementing core logic
   
   def update_context(result: PluginResult) -> Dict[str, Any]:
       # Pure function for context updates
   ```

3. **Plugin Class**
   ```python
   class ExamplePlugin(PluginBase):
       async def run(self, context: AVCTContext) -> None:
           # 1. Validate inputs
           # 2. Create config
           # 3. Run core logic
           # 4. Update context
   ```

#### Testing Guidelines

1. **Unit Tests**
   - Test pure functions independently
   - Use mock data structures
   - Test edge cases and error conditions

2. **Integration Tests**
   - Test full plugin execution
   - Verify context updates
   - Test with mock mode for external dependencies

#### Common Pitfalls

1. **Avoid**
   - Storing state in plugin instances
   - Direct context modification in pure functions
   - Hidden side effects
   - Complex inheritance hierarchies

2. **Prefer**
   - Immutable data structures
   - Explicit dependencies
   - Pure functions
   - Composition over inheritance

#### Example Implementation

```python
# Domain types
@dataclass(frozen=True)
class Config:
    input_path: str
    output_dir: str

@dataclass
class Result:
    output_path: str
    metadata: Dict[str, Any] = field(default_factory=dict)

# Pure functions
def process_content(config: Config) -> Result:
    # Process content
    return Result(output_path=processed_path)

def update_context(result: Result) -> Dict[str, Any]:
    return {
        "output_path": result.output_path,
        "metadata": result.metadata
    }

# Plugin implementation
class ExamplePlugin(PluginBase):
    async def run(self, context: AVCTContext) -> None:
        if "input_path" not in context:
            raise ValueError("No input path provided")

        config = Config(
            input_path=context["input_path"],
            output_dir=context.artifacts_dir
        )

        try:
            result = process_content(config)
            context.update(update_context(result))
        except Exception as e:
            self.logger.error(f"Failed to process content: {e}")
            raise
```

#### Benefits

1. **Testability**
   - Pure functions are easy to test
   - No need to mock complex dependencies
   - Clear input/output contracts

2. **Maintainability**
   - Clear separation of concerns
   - Easy to understand data flow
   - Isolated side effects

3. **Reliability**
   - Immutable data prevents bugs
   - Explicit error handling
   - Consistent logging

4. **Extensibility**
   - Easy to add new functionality
   - Clear interfaces for new plugins
   - Composable components

---

*Last updated: 2025-01-23*  
*Author: AVCT Team*