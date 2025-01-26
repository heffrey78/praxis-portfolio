Below is a proposed **final Markdown version** of your **CLI Flow Documentation**, incorporating best practices for orienting new developers. This includes not only *what* each component does, but also *why* it exists and how it all fits together. The end result can serve as a teaching tool, guiding readers through the codebase and the reasons behind its design.

---

# CLI Flow Documentation

**Diagram Reference**: [`cli-flow.mmd`](./cli-flow.mmd)

> **Tip**: Use the Mermaid diagram to visualize how the CLI orchestrates pipeline execution. This document provides the **why** behind each node in the diagram.

---

## Table of Contents
1. [Overview of the CLI Flow](#overview-of-the-cli-flow)
2. [Main Flow Components](#main-flow-components)
3. [Core Services](#core-services)
4. [Pipeline Setup & Validation](#pipeline-setup--validation)
5. [Execution Flow](#execution-flow)
6. [Progress Reporting](#progress-reporting)
7. [Error Handling & Parallel Execution](#error-handling--parallel-execution)
8. [Context Management](#context-management)
9. [Plugin System](#plugin-system)
10. [FAQ: Why These Patterns?](#faq-why-these-patterns)

---

## Overview of the CLI Flow

The **CLI Flow** diagram shows how a user command (e.g., `avct pipeline youtube_basic`) evolves into **actual pipeline execution**. Each numbered step represents a **key stage** in:
1. Parsing arguments
2. Setting up the pipeline
3. Running the pipeline via a DAG (Directed Acyclic Graph)
4. Reporting progress
5. Managing artifacts and tasks

This architecture enables **flexible** and **extensible** pipelines while ensuring **type-safe parameter handling** and **parallel execution** of pipeline steps. 

---

## Main Flow Components

### 1. CLI Entry Point
- **File**: [`backend2/avct/__main__.py`](../avct/__main__.py)
- **Function**: `main()`
- **Purpose**: **Launches** the CLI application. Initializes top-level parsing and decides which subcommand to run.
- **Why**: Centralizing the CLI entry in `__main__.py` follows Python convention and ensures a single, maintainable start point.

### 2. Parser Creation
- **File**: [`backend2/avct/cli.py`](../avct/cli.py)
- **Function**: `create_parser()`
- **Purpose**: Builds the **main** argument parser with subcommands like `pipeline`, `list`, `show`.
- **Why**: Standardizes CLI behavior and enforces consistent usage patterns (`avct pipeline ...`).

### 3. Pipeline Parser Creation
- **File**: [`backend2/avct/cli.py`](../avct/cli.py)
- **Function**: `create_pipeline_parser(pipeline_def)`
- **Purpose**: Dynamically creates arguments from the pipeline definition’s parameters.
- **Why**: Pipelines can define **custom** parameters (e.g., `--video_url`). This makes CLI usage *dynamic* and *extensible*.

### 4. Parameter Parsing
- **File**: [`backend2/avct/cli.py`](../avct/cli.py)
- **Function**: `parse_param_value(value: str, param_type: str)`
- **Purpose**: Converts command-line strings to typed values (int, bool, str).
- **Why**: Ensures **type safety** and helps catch errors early (e.g., if a user passes `abc` for a parameter expecting an integer).

### 5. Pipeline Execution
- **File**: [`backend2/avct/cli.py`](../avct/cli.py)
- **Function**: `run_pipeline(pipeline_name, param_values, container)`
- **Purpose**: Orchestrates pipeline execution:
  1. Retrieves the definition from **PipelineRegistry**
  2. Creates a new task via **TaskManager**
  3. Builds an **AVCTContext**
  4. Calls the orchestrator to run
- **Why**: Consolidates the steps needed to bridge CLI inputs and the pipeline’s DAG-based execution.

---

## Core Services

### DependencyContainer
- **File**: [`backend2/avct/dependency_container.py`](../avct/dependency_container.py)
- **Purpose**: Central **service locator** that grants access to pipeline registry, task manager, artifact manager, etc.
- **Why**: Reduces code coupling. Instead of scattering instantiations throughout the code, everything is requested from a single container.

### TaskManager
- **File**: [`backend2/avct/task_manager.py`](../avct/task_manager.py)
- **Purpose**: Creates tasks, tracks status, organizes task directories.
- **Why**: Each pipeline run is a *task* with a unique ID, so we can record artifacts, parameters, and progress.

### ArtifactManager
- **File**: [`backend2/avct/artifact_manager.py`](../avct/artifact_manager.py)
- **Purpose**: Saves and retrieves **artifacts** (files) associated with a task.
- **Why**: Ensures consistent structure across tasks (`artifacts/<task_id>`) and centralized reading/writing logic.

### PipelineRegistry
- **File**: [`backend2/avct/dependency_container.py` or pipeline_registry.py](../avct/dependency_container.py)
- **Purpose**: Maintains available pipelines (loaded from YAML). 
- **Why**: Decouples pipeline definitions from CLI. Pipelines can be discovered, validated, and retrieved by ID.

---

## Pipeline Setup & Validation

1. **PipelineDefinition**:  
   - **File**: [`backend2/avct/pipeline_definition.py`](../avct/pipeline_definition.py)  
   - Lists steps, parameters (`ParamDefinition`), and metadata (`id`, `name`, `description`).

2. **validate_params**:  
   - **Location**: Possibly in [`backend2/avct/orchestrator.py`](../avct/orchestrator.py) or the CLI.  
   - Ensures required params are present and typed correctly.

3. **Why**:  
   - Pipelines differ. For example, *YouTube* pipeline needs `video_url`, while a *web scrape* pipeline needs `url`. This flexible approach ensures each pipeline can define custom parameters yet share a single flow.

---

## Execution Flow

### DAGExecutor
- **File**: [`backend2/avct/dag_executor.py`](../avct/dag_executor.py)
- **Method**: `executeDAG(context, steps)`
- **Purpose**: Runs steps in a **directed acyclic graph** (DAG) order.
- **Why**: Permits **parallel** execution (no step runs until dependencies are done). This speeds up pipeline runs and organizes complex logic.

**Key Internals**:
1. **_get_ready_steps()**: Identifies which steps can run now (no unmet dependencies).
2. **_run_with_retries()**: Runs a plugin multiple times if it fails and if the step supports retries.
3. **_report_progress()**: Notifies the orchestrator or CLI about the step’s status.

---

## Progress Reporting

### StepProgress
- **Where**: [`dag_executor.py`](../avct/dag_executor.py) or part of the orchestrator
- **Purpose**: Tracks each step’s status: *pending*, *running*, *completed*, *failed*.
- **Why**: Transparency. Developers (and the CLI) can see how far the pipeline has progressed, or diagnose failures quickly.

### print_step_progress
- **File**: [`backend2/avct/cli.py`](../avct/cli.py)
- **Purpose**: Displays live progress in the CLI. 
- **Why**: **User Experience**. Real-time feedback fosters trust and helps identify issues early.

---

## Error Handling & Parallel Execution

### Retry Logic
- Steps can fail, but sometimes a retry is enough (e.g., transient network error).
- **Why**: Minimizes manual restarts. Non-critical steps can fail *without* halting the entire pipeline.

### Critical vs Non-critical Steps
- If a critical step fails, the pipeline halts.
- If a non-critical step fails, pipeline continues, and the step is marked as failed.
- **Why**: Provides fine-grained control over a pipeline’s fault tolerance.

### Parallel Execution
- **asyncio** is used to run multiple steps in parallel if their dependencies are satisfied.
- A **Semaphore** can limit concurrency if needed.
- **Why**: Speeds up complex pipelines (for instance, summarizing, generating QA, and detecting chapters can run concurrently).

---

## Context Management

### AVCTContext
- **File**: [`backend2/avct/context.py`](../avct/context.py)
- **Purpose**: Stores task data (e.g., `task_id`, user parameters, partial results).
- **Why**: Shared between steps so each plugin can read prior results and produce new ones.

**Example**:
```python
context["video_url"] = "https://youtube.com/..."
# Step: video_download -> context["video_path"] = "/path/to/video"
# Step: audio_extract -> context["audio_path"] = "/path/to/audio"
```

---

## Plugin System

### PluginBase
- **File**: [`backend2/avct/plugins/plugin_base.py`](../avct/plugins/plugin_base.py)
- **Purpose**: Abstract class that all plugins must extend.
- **Why**: Enforces a consistent interface (`run(context)`) and standard approach to config, requirements, and outputs.

### Plugin Discovery
- **File**: [`backend2/avct/plugin_discovery.py`](../avct/plugin_discovery.py)
- **Purpose**: Dynamically imports and registers plugins found in the `plugins/` directory.
- **Why**: Makes adding new plugins as simple as creating a `.py` in the right place.

### StepRegistry
- **File**: [`backend2/avct/step_registry.py`](../avct/step_registry.py)
- **Purpose**: Maps plugin **names** (e.g., `"video_download"`) to plugin classes.
- **Why**: Allows the DAGExecutor to say, “I need `video_download`” and get the correct plugin object without large `if-else` blocks.

---

## FAQ: Why These Patterns?

1. **Why a DAG for pipeline steps?**  
   - A DAG ensures you only run a step after its prerequisites finish. This naturally allows parallel runs for independent steps.

2. **Why use a central `DependencyContainer`?**  
   - It standardizes how services (like TaskManager or ArtifactManager) are retrieved, prevents “spaghetti imports,” and simplifies mocking in tests.

3. **Why differentiate `TaskManager` and `ArtifactManager`?**  
   - They solve different concerns. Task creation/tracking is separate from file IO. This separation keeps each class focused and more testable.

4. **Why define parameters in the pipeline definition instead of code?**  
   - Encourages a **configuration-as-code** approach. Non-developers can tweak parameters in YAML without diving into the code.

5. **Why typed parameter parsing?**  
   - Minimizes runtime errors (e.g., passing a string instead of an integer for a step that expects a numeric value). It’s part of a robust, user-friendly CLI.

---

**Conclusion**:  
This document, paired with the **CLI Flow** [Mermaid diagram](./cli-flow.mmd), should help developers understand both the **technical** and the **conceptual** reasons behind the AVCT CLI’s design. By seeing *how* components interact (diagram) and *why* each one is important (documentation), new contributors can ramp up quickly and **develop with confidence**.

> **Additional Reading**:  
> - [Architecture Guide](avct-uml-flow.md) for overall pipeline structure  
> - [Plugin Development Guidelines](development.md) for best practices on writing and testing plugins.
