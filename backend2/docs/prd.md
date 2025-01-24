Below is a Product Requirements Document (PRD) for refactoring the existing AudioVideo Compression Toolkit (AVCT) codebase into a more flexible, parallelizable, DAG-driven pipeline architecture. This PRD is broken down into **incremental, testable steps** so a developer can follow it methodically.

---

# Product Requirements Document (PRD)

## 1. Overview

The AudioVideo Compression Toolkit (AVCT) processes audio-video inputs (e.g., from YouTube links) and other content types through a flexible, parallelizable pipeline architecture. The system supports:

1. Parallel execution of independent tasks
2. Multiple content types (videos, web pages, PDFs)
3. Declarative pipeline definitions in YAML
4. Task-based execution with artifact management
5. Plugin-based extensibility

**Goal**: Provide a robust pipeline orchestration system that supports both sequential dependencies (like "download → extract → transcribe") and parallel tasks (like summary, overview, QA), with proper artifact management and progress tracking.

## 2. Core Components

### 2.1 Dependency Container

The `DependencyContainer` provides a central registry for all system components:

```python
class DependencyContainer:
    def __init__(self, config: Dict[str, Any]):
        self._config = config
        self._instances = {}
    
    def get_pipeline_registry(self) -> PipelineRegistry
    def get_step_registry(self) -> StepRegistry
    def get_task_manager(self) -> TaskManager
    def get_artifact_manager(self) -> ArtifactManager
```

Key responsibilities:
- Managing component lifecycles
- Providing access to registries and managers
- Configuring system-wide settings

### 2.2 Task Management

Tasks are atomic pipeline executions with:
- Unique task ID (UUID)
- Dedicated artifact directory
- Parameter tracking for reproducibility
- Status tracking (created, running, completed, failed)

```python
class TaskManager:
    def create_task(self, pipeline_id: str, params: Dict[str, Any]) -> str
    def get_task_dir(self, task_id: str) -> Path
    def find_task_by_params(self, pipeline_id: str, param_name: str, param_value: str) -> Optional[str]
```

### 2.3 Artifact Management

Artifacts are organized by task:
```
artifacts/
├── <task_id>/
│   ├── task_metadata.json
│   ├── video.mp4
│   ├── audio.mp3
│   └── transcript.txt
└── task_history.json
```

The `ArtifactManager` provides:
- Task-specific directory creation
- Artifact saving/loading
- Content type handling (text, JSON, binary)

### 2.4 Pipeline Definition

Pipelines are defined in YAML with:
- Required parameters
- Step dependencies
- Plugin configurations
- Error handling policies

Example:
```yaml
id: youtube_basic
name: Basic YouTube Pipeline
description: Downloads and processes a YouTube video
params:
  - name: video_url
    type: string
    required: true
    description: YouTube video URL
steps:
  - name: download
    plugin: video_download
    depends_on: []
    critical: true
  - name: extract_audio
    plugin: audio_extract
    depends_on: [download]
    critical: true
  - name: transcribe
    plugin: audio_transcribe
    depends_on: [extract_audio]
    critical: true
```

### 2.5 Plugin System

Plugins are discovered and loaded automatically:
- Source plugins (video_download, web_scrape)
- Transform plugins (audio_extract, transcribe)
- Analysis plugins (summarize, qa, chapters)

Each plugin:
- Inherits from `PluginBase`
- Implements `async run(context: AVCTContext)`
- Can access task artifacts through context
- Reports progress and handles errors

### 2.6 Progress Reporting

The system provides real-time progress updates:
```python
class StepProgress:
    step_name: str
    status: str  # pending, running, completed, failed
    error: Optional[str]
    retries: int
```

Progress callbacks enable:
- CLI progress display
- Status monitoring
- Error reporting
- Retry tracking

## 3. Execution Flow

1. **CLI Command**:
   ```bash
   avct pipeline youtube_basic --video_url="https://..."
   ```

2. **Task Creation**:
   - Generate task ID
   - Create task directory
   - Record parameters

3. **Pipeline Loading**:
   - Load pipeline definition
   - Validate parameters
   - Initialize plugins

4. **DAG Execution**:
   - Build dependency graph
   - Execute steps in parallel when possible
   - Track progress
   - Handle failures

5. **Artifact Management**:
   - Save outputs in task directory
   - Record task completion
   - Clean up temporary files

## 4. Error Handling

The system provides robust error handling:
- Step-level retry logic
- Critical vs non-critical failures
- Detailed error reporting
- Clean failure states

## 5. Testing Strategy

Tests cover:
- Unit tests for each component
- Integration tests for pipelines
- Mock plugins for testing
- Artifact cleanup in tests
- Progress reporting verification

## 6. Future Enhancements

Planned improvements:
- Pipeline templating
- Custom retry policies
- Resource management
- Pipeline visualization
- Task result caching

---

## 2. Objectives & Success Criteria

1. **DAG-Based Pipeline**:
   - Each step declares its dependencies, allowing the orchestrator to run steps in parallel when dependencies are satisfied.

2. **Plugin-Style Processors**:
   - Each processing step (e.g., "TranscribeAudio," "GenerateChapters") is encapsulated in a small plugin with a consistent interface.
   - We can add or remove plugins easily.

3. **Configuration as Code**:
   - A pipeline YAML/JSON defines step order, parallelization, and required inputs.  
   - The orchestrator reads this config and executes accordingly.

4. **Backward Compatibility**:
   - Existing functionality (download video, transcribe, summarize, etc.) must continue to work, though refactored into the new system.

5. **Incremental, Testable Refactoring**:
   - We will proceed in phases, ensuring each stage is validated with tests.

**Success** is achieved if we can run a pipeline for:
- YouTube input (video → audio → transcript → parallel tasks)
- Possibly other inputs (e.g., PDF, blog post)
- And easily add or remove new processing steps by editing the pipeline config.

---

## 3. Scope and Non-Scope

- **In-Scope**:
  - Introducing a DAG-based orchestrator.
  - Defining a plugin interface.
  - Splitting existing code into discrete plugins.
  - Adding or refactoring tests to confirm correct parallelization and ordering.

- **Non-Scope**:
  - Full UI changes are not required; only the backend architecture and pipeline logic are changing.
  - Not implementing a large distributed pub/sub system. We focus on an in-process DAG approach.

---

## 4. Proposed Architecture

### 4.1. High-Level Flow

1. **Load Pipeline Definition**: A YAML or JSON config specifying step order and dependencies.
2. **Build DAG**: The orchestrator constructs a directed acyclic graph of steps (e.g., "download_video → extract_audio → transcribe_audio → {summary, overview, chapters, QA} → finalize").
3. **Schedule Execution**:
   - Each step is a plugin that has `run(context)` and states its `depends_on`.
   - Once a step's dependencies are done, that step is free to run (in parallel if concurrency is available).
4. **Update Shared Context**:
   - Steps read and write from a shared `AVCTContext` or dictionary (files, transcripts, intermediate artifacts).
5. **Final Step** (optional aggregator) merges results or signals completion.

### 4.2. UML System Architecture Diagram (Mermaid)

```mermaid
---
title: AVCT Pipeline Architecture
---
classDiagram
    direction TB

    class DependencyContainer {
        -_config: Dict
        -_instances: Dict
        +get_pipeline_registry(): PipelineRegistry
        +get_step_registry(): StepRegistry
        +get_task_manager(): TaskManager
        +get_artifact_manager(): ArtifactManager
    }

    class TaskManager {
        +create_task(pipeline_id: str, params: Dict): str
        +get_task_dir(task_id: str): Path
        +find_task_by_params(pipeline_id: str, param: str, value: str): Optional[str]
    }

    class ArtifactManager {
        -base_dir: Path
        +save_artifact(task_id: str, name: str, content: Any)
        +get_artifact_path(task_id: str, name: str): Path
        +get_task_dir(task_id: str): Path
    }

    class PipelineOrchestrator {
        +runPipeline(task_id: str, params: Dict): void
        -_load_pipeline_definitions(): void
        -_validate_params(pipeline: PipelineDefinition, params: Dict): void
    }

    class PipelineDefinition {
        +id: str
        +name: str
        +description: str
        +params: List~ParamDefinition~
        +steps: List~StepConfig~
    }

    class ParamDefinition {
        +name: str
        +type: str
        +required: bool
        +description: str
    }

    class StepConfig {
        +name: str
        +plugin: str
        +depends_on: List~str~
        +critical: bool
    }

    class PluginBase {
        +async run(context: AVCTContext): void
        +requirements: List~str~
        +outputs: List~str~
    }

    class AVCTContext {
        +task_id: str
        +artifact_manager: ArtifactManager
        +save_artifact(name: str, content: Any): void
        +get_artifact_path(name: str): Path
    }

    class DAGExecutor {
        +executeDAG(context: AVCTContext, steps: List~StepConfig~, progress_callback: Callable): void
        -_report_progress(step: str, status: StepStatus, error: Optional[str]): void
    }

    class StepRegistry {
        +register(name: str, plugin_class: Type[PluginBase]): void
        +get_plugin(name: str): PluginBase
    }

    class PipelineRegistry {
        +register(pipeline: PipelineDefinition): void
        +get_pipeline(id: str): PipelineDefinition
        +get_all(): List~PipelineDefinition~
    }

    DependencyContainer --> PipelineRegistry : creates
    DependencyContainer --> StepRegistry : creates
    DependencyContainer --> TaskManager : creates
    DependencyContainer --> ArtifactManager : creates
    PipelineOrchestrator --> DependencyContainer : uses
    PipelineOrchestrator --> DAGExecutor : delegates execution
    PipelineDefinition --> ParamDefinition : contains
    PipelineDefinition --> StepConfig : contains
    DAGExecutor --> StepRegistry : gets plugins
    DAGExecutor --> PluginBase : executes
    PluginBase ..> AVCTContext : reads/writes
    AVCTContext --> ArtifactManager : uses
    TaskManager --> ArtifactManager : uses
```

### 4.3 Key Changes from Original Architecture

1. **Dependency Management**
   - Added `DependencyContainer` as central component manager
   - All core services are accessed through container

2. **Task & Artifact Management**
   - Added `TaskManager` for task lifecycle management
   - Added `ArtifactManager` for consistent artifact handling
   - Modified `AVCTContext` to work with task-specific paths

3. **Pipeline Configuration**
   - Added `ParamDefinition` for parameter validation
   - Enhanced `PipelineDefinition` with metadata
   - Added critical flag to `StepConfig`

4. **Progress Reporting**
   - Added progress callback to `DAGExecutor`
   - Added status reporting to step execution

5. **Registry Improvements**
   - Split registries for pipelines and plugins
   - Added registration methods
   - Added pipeline lookup capabilities

---
