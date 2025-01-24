# Development Guide

This document provides guidelines and best practices for **implementing and extending** the **Next-Gen AVCT Pipeline Architecture**. It also addresses five critical questions new developers typically have when approaching a codebase:

1. **Entry Point & Control Flow**  
2. **Core Domain Models & Data Structures**  
3. **System Boundaries & Integration Points**  
4. **Critical Paths & Error Handling**  
5. **Code Organization & Architectural Patterns**  

---

## Table of Contents

1. [Overview](#overview)  
2. [Understanding the Codebase](#understanding-the-codebase)  
   - [1. Entry Point & Control Flow](#1-entry-point--control-flow)  
   - [2. Core Domain Models & Data Structures](#2-core-domain-models--data-structures)  
   - [3. System Boundaries & Integration Points](#3-system-boundaries--integration-points)  
   - [4. Critical Paths & Error Handling](#4-critical-paths--error-handling)  
   - [5. Code Organization & Architectural Patterns](#5-code-organization--architectural-patterns)  
3. [Project Structure](#project-structure)  
4. [Core Components](#core-components)  
5. [Implementation Steps](#implementation-steps)  
6. [Adding or Modifying Plugins](#adding-or-modifying-plugins)  
7. [Parallel Execution & DAG Details](#parallel-execution--dag-details)  
8. [Testing Strategy](#testing-strategy)  
9. [References](#references)  
10. [Plugin Development Guidelines](#plugin-development-guidelines)

---

## Overview

The **Next-Gen AVCT Pipeline Architecture** uses a **DAG-based orchestrator** to run **modular processing steps** (plugins) in a **flexible, parallelizable** manner. Each plugin handles a single responsibility (e.g., downloading a video, extracting audio, summarizing text) and declares any prerequisites. The **PipelineOrchestrator** reads a YAML or JSON pipeline definition, then uses the **DAGExecutor** to schedule and run these plugins based on their dependencies.

### Goals

- **Modularity**: Each step (plugin) is independently testable and replaceable.
- **Parallelization**: Steps that do not depend on each other can run simultaneously.
- **Configuration as Code**: Pipeline definitions are stored in human-readable files (YAML/JSON).
- **Simplicity**: Keep code readable and composable; avoid deep inheritance trees.

---

## Understanding the Codebase

This section answers five common questions new developers ask when learning a new system.

### 1. Entry Point & Control Flow

**Question**: *Where does the application start, and how does control flow among components?*

- **CLI Entry Point**: The main entry is in `avct/__main__.py`. This is where `main()` is defined.
- **CLI Commands**: The user runs a command such as `avct pipeline <name>` or `avct list`.  
- **Pipeline Execution**: Once arguments are parsed, the system:
  1. **Loads** the requested pipeline definition from the `PipelineRegistry`.  
  2. **Creates** a new task (`TaskManager`), generating a unique `task_id`.  
  3. **Initializes** the `AVCTContext` (which includes references to artifacts, parameters, etc.).  
  4. **Calls** `PipelineOrchestrator.runPipeline()`, which in turn uses the `DAGExecutor` to **execute** each plugin step in dependency order.

This approach ensures a **clear, consistent flow** from CLI input → pipeline definition → task creation → DAG execution → final results.

### 2. Core Domain Models & Data Structures

**Question**: *What are the fundamental entities and how are they transformed?*

1. **PipelineDefinition**  
   - Defines the pipeline (its ID, name, steps, parameters).  
   - Typically loaded from YAML or JSON.

2. **StepConfig**  
   - A single pipeline step (with `name`, `plugin`, `depends_on`, etc.).  
   - Declares which plugin it uses and what dependencies must finish first.

3. **AVCTContext**  
   - A shared dictionary-like object storing pipeline execution data (e.g., `video_path`, `transcript`, etc.).  
   - Also holds references to `task_id` and the `artifact_manager`.

4. **Task**  
   - Represents a single pipeline run, identified by a `task_id`.  
   - Lives in `TaskManager`, which tracks creation time, parameters, and status.

5. **Artifacts**  
   - Files produced or consumed by pipeline steps. Each task has its own directory for these artifacts (`artifacts/<task_id>/...`).

### 3. System Boundaries & Integration Points

**Question**: *What external systems or services does AVCT integrate with?*

- **OpenAIClient**: Some plugins (e.g., transcription, summarization) connect to LLM-based services.  
- **File System**: The `ArtifactManager` writes and reads local files for artifacts.  
- **CLI**: The only public interface for users to start tasks.  
- **Plugins**: Each plugin might integrate with other external libraries (e.g., `yt_dlp` for YouTube downloads).

These boundaries are kept **modular** so that new integrations (e.g., another AI service or a new data store) can be added in separate plugins or via an updated `openai_client.py`.

### 4. Critical Paths & Error Handling

**Question**: *Where is the main business logic, and how do we handle failures?*

- **DAGExecutor**: The core logic of parallel step scheduling and **retries**.  
- **PipelineOrchestrator**: Validates pipeline parameters, sets up context, and orchestrates the DAG execution.  
- **Error Handling**:
  - Each step can specify whether it is **critical** or not.  
  - Failures in critical steps halt the pipeline; non-critical step failures are logged but do not stop the pipeline.  
  - Retry logic is built into the DAGExecutor’s `_run_with_retries()` method.  

### 5. Code Organization & Architectural Patterns

**Question**: *How is the code organized, and which patterns are used?*

1. **Dependency Injection** via the `DependencyContainer` ensures services like `TaskManager` or `PipelineRegistry` are accessed consistently.  
2. **Plugin System**: Steps are **pluggable** classes inheriting from `PluginBase`.  
3. **DAG Pattern**: Each pipeline is a DAG of steps, and the executor performs a topological sort.  
4. **Configuration as Code**: YAML/JSON pipeline definitions and a lightweight approach (no heavy frameworks).  
5. **Functional Elements**: Many plugins or transformations rely on pure functions to keep logic simple, testable, and side-effect free where possible.

---

## Project Structure

A typical layout follows:

```
├── README.md
├── artifacts
│   ├── 93188aa4-6fdf-4f01-a41c-f18b93afc563
│   │   ├── video.mp4
│   │   └── video_metadata.json
│   └── task_history.json
├── avct
│   ├── __init__.py
│   ├── __main__.py
│   ├── cli.py
│   ├── core
│   │   ├── __init__.py
│   │   ├── artifact_manager.py
│   │   ├── container_base.py
│   │   ├── context.py
│   │   ├── dag_executor.py
│   │   ├── dependency_container.py
│   │   ├── openai_client.py
│   │   ├── orchestrator.py
│   │   ├── pipeline_definition.py
│   │   ├── plugin_discovery.py
│   │   ├── step_config.py
│   │   ├── step_registry.py
│   │   └── task_manager.py
│   ├── pipelines
│   │   ├── web_scrape.yaml
│   │   ├── youtube_analysis.yaml
│   │   ├── youtube_basic.yaml
│   │   ├── youtube_full_analysis.yaml
│   │   ├── youtube_transcribe.yaml
│   │   └── youtube_with_audio.yaml
│   ├── plugins
│   │   ├── __init__.py
│   │   ├── plugin_base.py
│   │   ├── source
│   │   │   ├── __init__.py
│   │   │   ├── video_download.py
│   │   │   └── web_scrape.py
│   │   └── transform
│   │       ├── __init__.py
│   │       ├── audio_extract.py
│   │       ├── audio_transcribe.py
│   │       ├── chapter_detect.py
│   │       ├── content_overview.py
│   │       ├── content_qa.py
│   │       └── content_summarize.py
│   └── tests
│       ├── __init__.py
│       ├── conftest.py
│       ├── test_artifact_manager.py
│       ├── test_cli.py
│       ├── test_dag_executor.py
│       ├── test_dependency_container.py
│       ├── test_full_pipeline.py
│       ├── test_orchestrator.py
│       ├── test_plugin_discovery.py
│       ├── test_registry_and_plugins.py
│       ├── test_task_manager.py
│       ├── test_transcribe_pipeline.py
│       ├── test_web_pipeline.py
│       └── test_web_scrape.py
├── custom_artifacts
├── docs
│   ├── avct-uml-flow.mmd
│   ├── avct-uml-flow.svg
│   ├── cli-flow-details.md
│   ├── cli-flow.mmd
│   ├── cli-flow.svg
│   ├── development.md
│   ├── pipeline_params.md
│   ├── prd.md
│   └── task.md
├── poetry.lock
└── pyproject.toml

```

- **orchestrator.py**: Main interface for pipeline runs (`runPipeline`).  
- **pipeline_definition.py**: Data structure describing the pipeline.  
- **step_config.py**: Definition of each pipeline step’s properties.  
- **plugin_base.py**: Abstract class for all plugins.  
- **context.py**: Holds shared runtime state.  
- **dag_executor.py**: Handles parallel execution in dependency order.  
- **step_registry.py**: Plugin discovery and registration.  
- **openai_client.py**: Communication with external AI services.  
- **plugins/**: Contains actual plugin implementations (source, transform, analysis steps).

---

## Core Components

### PipelineOrchestrator
- **Method**: `runPipeline(context, pipelineDefinition)`  
- **Role**: Validates pipeline, sets up the execution environment, calls `DAGExecutor`.  
- **Why**: This is the *heart* of high-level pipeline coordination.

### PipelineDefinition
- **Role**: Container for pipeline ID, name, parameters, and steps.  
- **Why**: A single, canonical object for pipeline structure, loaded from YAML/JSON.

### StepConfig
- **Role**: Describes each step (plugin name, dependencies, etc.).  
- **Why**: Decouples plugin logic from pipeline logic.

### PluginBase
- **Role**: Common interface (`run(context)`) all plugins implement.  
- **Why**: Uniform structure for each step, making them swappable.

### AVCTContext
- **Role**: Shared data container (dict-like).  
- **Why**: Minimizes global state. Each pipeline run is isolated by a unique context.

### DAGExecutor
- **Role**: Builds a DAG from steps, resolves ordering, runs steps in parallel if possible.  
- **Why**: Automates concurrency and ensures the pipeline’s dependencies are enforced.

### StepRegistry
- **Role**: Maintains a map of plugin name → plugin class.  
- **Why**: Keeps plugin lookup dynamic (no giant `if/else` block).

### Plugins
- **Examples**: `VideoDownloadPlugin`, `AudioExtractPlugin`, etc.  
- **Why**: Each plugin does one task well, encouraging modular design and easier testing.

---

## Implementation Steps

Below is a *recommended* approach to **incrementally** implement or extend this architecture:

1. **Configure the Registry**:  
   ```python
   registry = StepRegistry()
   registry.register_plugin("video_download", VideoDownloadPlugin)
   # ...
   ```
2. **Load a Pipeline**:  
   - Parse a YAML (or JSON) file  
   - Create a `PipelineDefinition` with `steps`  
3. **Resolve & Schedule**:  
   - Either implement a `_resolveDependencies()` helper or rely on `DAGExecutor` to do it.  
   - `_scheduleStepsInDAG(definition)` calls `DAGExecutor.executeDAG(...)`.  
4. **Implement `executeDAG`**:  
   - Builds a graph from `depends_on`.  
   - Identifies steps with no dependencies → runs them.  
   - Marks them complete → runs newly unblocked steps, etc.  
5. **Plugin Logic**:  
   ```python
   def run(self, context):
       url = context["video_url"]
       # Download logic
       context["video_path"] = "downloaded_file.mp4"
   ```
6. **Parallel Execution** (Optional):  
   - Use `asyncio` or a thread pool.  
   - Ensure concurrency safety if multiple steps update the same context keys.  
7. **Testing**:  
   - **Unit Tests** for each plugin.  
   - **Integration Tests** for full pipeline runs.  
   - Check concurrency stability if steps run in parallel.

---

## Adding or Modifying Plugins

1. **Create a new file** in `plugins/` named after the new task.  
2. **Inherit** from `PluginBase`, implement `run(context)`.  
3. **Register** the new plugin in `step_registry.py` or let `plugin_discovery` handle it.  
4. **Add** the step to a pipeline definition.

```yaml
steps:
  - name: "extract_pdf"
    plugin: "pdf_extractor"
    depends_on: []
```

---

## Parallel Execution & DAG Details

- **Topological Sorting**: The DAGExecutor collects “ready” steps (all dependencies done) and runs them.  
- **Thread/Async Safety**: If concurrency is used, ensure each plugin writes to *unique* keys in context or uses locks.  
- **Completion**: Steps that depend on multiple prior steps only run after *all* those prior steps complete.

---

## Testing Strategy

### Unit Tests
- **Each Plugin**:  
  1. Supply a mocked `AVCTContext`  
  2. Call `plugin.run(context)`  
  3. Verify outputs in `context`

### Integration Tests
- **Sample Pipeline**:  
  1. YAML/JSON defining steps  
  2. `PipelineOrchestrator` + new `AVCTContext`  
  3. `runPipeline` → confirm final artifacts

### Performance / Concurrency Tests
- **Parallel Steps**:  
  1. Confirm correct step ordering  
  2. Ensure system stability with multiple concurrent tasks  
  3. Validate no race conditions in shared data

---

## References

1. **Gary Bernhardt** – [*Functional Core, Imperative Shell*](https://www.youtube.com/watch?v=m0u5EbEpSgo)  
2. **Martin Fowler** – [*Patterns of Enterprise Application Architecture*](https://martinfowler.com/books/eaa.html)  
3. **Apache Airflow** – [*Conceptual DAG Orchestration Patterns*](https://airflow.apache.org/docs/apache-airflow/stable/)  
4. **Python Packaging** – [*Entry Points and Plugin Systems*](https://packaging.python.org/en/latest/specifications/entry-points/)

---

## Plugin Development Guidelines

### Plugin Constructor Pattern

Always use a consistent constructor signature, especially for advanced plugins:

```python
class MyPlugin(PluginBase):
    def __init__(
        self,
        openai_client=None,
        artifact_manager=None,
        config=None,
        specific_param: str = "default",
        mock_mode: bool = False
    ):
        super().__init__(openai_client, artifact_manager, config)
        self.specific_param = specific_param
        self.mock_mode = mock_mode
        # Override from config if present
        if config:
            self.mock_mode = config.get("mock_mode", self.mock_mode)
            self.specific_param = config.get("specific_param", self.specific_param)
```

#### Constructor Guidelines

1. **Standard Dependencies**:  
   - Accept `openai_client`, `artifact_manager`, and `config` as the first parameters.  
   - Pass them to `super().__init__`.  
2. **Plugin-Specific Parameters**:  
   - Add them after standard dependencies, with defaults.  
   - Use Python type hints.  
3. **Configuration Priority**:  
   - Direct constructor arguments are defaults.  
   - `config` dict overrides them if present.  
4. **Type Safety**:  
   - Validate or cast as needed.  

### Functional Plugin Architecture

#### Core Principles

1. **Immutable Data Structures**  
   - Use `@dataclass(frozen=True)` for configs to avoid accidental mutation.  
2. **Pure Functions for Core Logic**  
   - Keep *business logic* in standalone functions; they accept input and return output with minimal side effects.  
3. **Explicit Context Updates**  
   - Return a dict of changes from your pure functions, then integrate them into `context`.  
4. **Error Handling & Logging**  
   - Use structured exceptions, log where appropriate, and re-raise if needed.

#### Plugin Structure Example

```python
@dataclass(frozen=True)
class PluginConfig:
    input_path: str
    output_dir: str

@dataclass
class PluginResult:
    output_path: str
    metadata: Dict[str, Any] = field(default_factory=dict)

def process_content(config: PluginConfig) -> PluginResult:
    # Pure function implementing core logic
    return PluginResult(
        output_path="/some/path",
        metadata={"info": "details"}
    )

def update_context(result: PluginResult) -> Dict[str, Any]:
    return {
        "output_path": result.output_path,
        "metadata": result.metadata
    }

class ExamplePlugin(PluginBase):
    async def run(self, context: AVCTContext) -> None:
        if "input_path" not in context:
            raise ValueError("No input path provided.")

        config = PluginConfig(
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

### Benefits of This Approach

1. **Testability**: Pure functions are easy to test in isolation.  
2. **Maintainability**: Logic is clear and separated from side effects.  
3. **Reliability**: Immutable data structures help avoid accidental mutations.  
4. **Extensibility**: Additional plugin steps are straightforward to create by following the same pattern.

---

*Last Updated: 2025-01-24*  
*Author: AVCT Team*  