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

---

*Last updated: 2025-01-23*  
*Author: AVCT Team*