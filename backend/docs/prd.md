Below is a Product Requirements Document (PRD) for the Praxis codebase's flexible, parallelizable, DAG-driven pipeline architecture. This document reflects the current implementation and is organized to provide a comprehensive overview of the system.

---

# Product Requirements Document (PRD)

## 1. Overview

Praxis processes audio-video inputs (e.g., from YouTube links) and other content types through a flexible, parallelizable pipeline architecture. The system supports:

1. Parallel execution of independent tasks
2. Multiple content types (videos, web pages, PDFs)
3. Declarative pipeline definitions in YAML
4. Task-based execution with artifact management
5. Plugin-based extensibility with declarative interfaces
6. Dynamic pipeline generation based on input/output types
7. Multiple AI provider integration

**Goal**: Provide a robust pipeline orchestration system that supports both sequential dependencies (like "download → extract → transcribe") and parallel tasks (like summary, overview, QA), with proper artifact management and progress tracking.

## 2. Core Components

### 2.1 CLI Structure

The CLI is built with Typer and organizes commands into logical groups:

```python
class CLI:
    def main():
        # Create the main application
        app = typer.Typer(help="Praxis - Tools")
        
        # Add subcommands
        app.add_typer(pipeline.app, name="pipeline")
        app.add_typer(dynamic.app, name="dynamic")
        app.add_typer(plugin.app, name="plugin")
        app.add_typer(task_history.app, name="task_history")
```

Main command groups:
- **pipeline**: Manage and run content processing pipelines
  - **list**: List all available pipelines
  - **show**: Show details for a specific pipeline
  - **run**: Execute a pipeline with parameters
  - **history**: Show recent task history
  - **export**: Export task artifacts
- **dynamic**: Generate dynamic pipelines
  - **generate**: Build a pipeline that connects input to output types
  - **show_capabilities**: Display plugin capabilities
- **plugin**: Manage individual plugins
  - **list**: List available plugins
  - **info**: Show plugin details
  - **run**: Execute a single plugin with parameters
- **task_history**: Manage task execution history
  - **list**: Show execution history
  - **show**: Show details for a specific task
  - **clear**: Clear task history

### 2.2 Dependency Container

The `DependencyContainer` provides a central registry for all system components:

```python
class DependencyContainer:
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self._config = config or {}
        self._instances = {}
    
    def get_pipeline_registry(self) -> PipelineRegistry
    def get_step_registry(self) -> StepRegistry
    def get_task_manager(self) -> TaskManager
    def get_artifact_manager(self) -> ArtifactManager
    def get_service_registry(self) -> ServiceRegistry
    def get_orchestrator(self) -> PipelineOrchestrator
    def register_instance(self, cls: Type, instance: Any) -> None
    def get_instance(self, cls: Type) -> Any
```

Key responsibilities:
- Managing component lifecycles
- Providing access to registries and managers
- Configuring system-wide settings
- Loading pipeline definitions from YAML files
- Loading provider configurations

### 2.3 Task Management

Tasks are atomic pipeline executions with:
- Unique task ID (UUID)
- Dedicated artifact directory
- Parameter tracking for reproducibility
- Status tracking (created, running, completed, failed)
- Step progress tracking

```python
class TaskManager:
    def create_task(self, pipeline_id: str, params: Dict[str, Any]) -> str
    def get_task_dir(self, task_id: str) -> Path
    def find_task_by_params(self, pipeline_id: str, param_name: str, param_value: str) -> Optional[str]
    def get_task_history(self) -> List[Dict]
    def get_task_details(self, task_id: str) -> Optional[Dict]
    def update_step_progress(self, task_id: str, step_name: str, status: str, error: Optional[str] = None, start_time: Optional[float] = None, end_time: Optional[float] = None, plugin: Optional[str] = None) -> None
    def clear_history(self) -> int
```

### 2.4 Artifact Management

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

```python
class ArtifactManager:
    def save_artifact(self, task_id: str, filename: str, content: Any, subdir: Optional[str] = None) -> Path
    def read_artifact(self, task_id: str, filename: str) -> Any
    def artifact_exists(self, task_id: str, filename: str) -> bool
    def get_task_dir(self, task_id: str) -> Path
    def write_text(self, task_id: str, filename: str, content: str) -> Path
    def write_binary(self, task_id: str, filename: str, content: bytes) -> Path
```

### 2.5 Pipeline Definition

Pipelines are defined in YAML with:
- Required parameters
- Step dependencies
- Plugin configurations
- Error handling policies
- Loop constructs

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
  - name: provider
    type: string
    required: false
    description: AI provider to use
    default: openai
steps:
  - name: download
    plugin: video_download
    depends_on: []
    fail_on_error: true
  - name: extract_audio
    plugin: audio_extract
    depends_on: [download]
    fail_on_error: true
  - name: transcribe
    plugin: audio_transcribe
    depends_on: [extract_audio]
    fail_on_error: true
    config:
      model: whisper-1
  - name: process_articles
    plugin: content_process
    depends_on: [transcribe]
    loop_config:
      collection: articles
      item_name: article
      index_name: index
      body:
        - name: summarize_article
          plugin: content_summarize
          depends_on: []
```

The loop_config enables iteration over collections or conditional loops, with:
- Collection-based iteration over items in context
- Count-based iteration for fixed repetitions
- Condition-based iteration until a condition is met
- Body steps that execute for each iteration

### 2.6 Service Registry and Providers

The system supports multiple AI service providers through a provider abstraction:

```python
class ServiceRegistry:
    def register_provider(self, provider_id: str, provider_class: Type) -> None
    def get_chat_provider(self, provider_id: Optional[str] = None) -> ChatProvider
    def load_config(self, config_path: Path) -> None
```

Supported providers:
- **OpenAI**: For GPT-based completions and embeddings
- **Azure OpenAI**: For Azure-hosted models
- Other providers can be added via plugins

Provider interfaces:
```python
class ChatProvider:
    supported_models: List[str]
    async def chat(self, messages: List[Dict], model: Optional[str] = None) -> Dict
    async def complete(self, prompt: str, model: Optional[str] = None) -> str
    async def embed(self, text: str, model: Optional[str] = None) -> List[float]
```

### 2.7 Plugin System

The system supports two plugin approaches:

#### Modern Declarative Plugin Pattern

Uses Pydantic models for input/output/config definitions:

```python
class MyPlugin(PluginBase):
    # Declarative model definitions
    input = MyPluginInput    # Pydantic model defining inputs
    output = MyPluginOutput  # Pydantic model defining outputs
    config = MyPluginConfig  # Pydantic model defining configuration
    
    NAME = "my_plugin"
    VERSION = "1.0.0"
    DESCRIPTION = "This plugin does something amazing"
    
    async def run(self, context: PipelineContext) -> MyPluginOutput:
        # Implementation
        pass
```

Input/Output models define available types:
```python
class MyPluginInput(BaseModel):
    content: str = Field(..., description="Content to process")
    
    class Config:
        input_types = ["transcript", "text"]  # What this plugin accepts
        input_descriptions = {
            "transcript": "Transcript of audio content",
            "text": "Generic text content"
        }

class MyPluginOutput(BaseModel):
    processed_content: str = Field(..., description="Processed content")
    
    class Config:
        output_types = ["processed_text"]  # What this plugin produces
        output_descriptions = {
            "processed_text": "Processed text output"
        }
```

#### Legacy Plugin Pattern (Deprecated)

Uses class attributes for type definitions:

```python
class LegacyPlugin(PluginBase):
    INPUT_TYPES = ["transcript", "text"]
    OUTPUT_TYPES = ["processed_text"]
    TYPE_DESCRIPTIONS = {
        "transcript": "Transcript of audio content",
        "text": "Generic text content",
        "processed_text": "Processed text output"
    }
    
    async def run(self, context: PipelineContext) -> None:
        # Implementation
        pass
```

### 2.8 Dynamic Pipeline Generation

The system can automatically generate pipelines based on input and output types:

```python
class PipelineBuilder:
    def register_plugin(self, name: str, plugin_class: Type) -> None
    def build_plugin_graph(self, input_type: str, output_types: Set[str]) -> Dict
    def get_all_output_types(self) -> Set[str]
```

Example usage:
```python
# Build a pipeline that converts a video_url to a summary and chapters
builder = PipelineBuilder()
graph = builder.build_plugin_graph("video_url", {"summary", "chapters"})
pipeline = {
    "id": "dynamic_video_to_summary_chapters",
    "name": "Dynamic Video Pipeline",
    "steps": [...]  # Steps generated from the graph
}
```

### 2.9 Context Management

The `PipelineContext` provides a shared state for plugins:

```python
class PipelineContext:
    def __init__(self, task_id: str, artifact_manager: ArtifactManager) -> None
        self.task_id = task_id
        self.artifact_manager = artifact_manager
        self._data = {}
        
    def __getitem__(self, key: str) -> Any
    def __setitem__(self, key: str, value: Any) -> None
    def update(self, values: Dict) -> None
    def copy(self) -> PipelineContext
    def get_artifact_path(self, filename: str) -> Path
    def save_artifact(self, filename: str, content: Any) -> Path
    def set_provider(self, provider: ChatProvider, model: Optional[str] = None) -> None
    def get_provider(self) -> ChatProvider
    def set_current_step(self, step_name: str) -> None
    def set_container(self, container: DependencyContainer) -> None
```

### 2.10 Pipeline Execution

Pipeline execution is managed by `PipelineExecutor` and `DAGExecutor`:

```python
class PipelineExecutor:
    def __init__(self, container: DependencyContainer) -> None
    def execute(self, pipeline: PipelineDefinition, params: Dict, quiet: bool = False, verbose: bool = False) -> Tuple[bool, str]
    def close(self) -> None
    
    async def _execute_async(self, pipeline: PipelineDefinition, params: Dict, quiet: bool, verbose: bool) -> None
```

```python
class DAGExecutor:
    def __init__(self, container: Union[DependencyContainer, StepRegistry], max_workers: Optional[int] = None, use_connections: bool = True) -> None
    # Key components initialized by DAGExecutor:
    # self._dag_validator: DAGValidator
    # self._state: DAGState
    # self._loop_executor_strategy: LoopExecutionStrategy
    # self._plugin_input_resolver: PluginInputResolver
    # self._plugin_invoker: PluginInvoker
    # self.output_handler: PluginOutputHandler

    def set_progress_callback(self, callback: Callable) -> None
    
    async def executeDAG(self, context: PipelineContext, steps: List[StepConfig]) -> None
    # _execute_loop is now primarily a delegation to LoopExecutionStrategy
    async def _execute_loop(self, context: PipelineContext, step: StepConfig) -> Tuple[Optional[Any], List[Any]]:
    async def _run_with_retries(self, plugin_instance: PluginBase, context_arg: PipelineContext, step: StepConfig, attempt: int = 0, max_retries: int = 3) -> Any:
    # _get_ready_steps logic is now part of DAGState.is_step_ready combined with DAGExecutor orchestration
    def _report_progress(self, step_name: str, status: str, error: Optional[Exception] = None, artifacts: Optional[List[Any]] = None) -> None:
```

### 2.11 Progress Reporting

The system provides real-time progress updates:
```python
@dataclass
class StepProgress:
    step_name: str
    status: StepStatus  # "pending", "running", "completed", "failed" 
    error: Optional[Exception] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    step_number: Optional[int] = None
    total_steps: Optional[int] = None
    group_name: Optional[str] = None
```

Progress callbacks enable:
- CLI progress display
- Task history updates
- Status monitoring
- Error reporting

## 3. Execution Flow

1. **CLI Command**:
   ```bash
   praxis pipeline run youtube_basic --video_url="https://..." --provider="openai"
   ```

2. **Task Creation**:
   - `PipelineExecutor` loads the pipeline definition
   - `TaskManager` generates a task ID
   - `ArtifactManager` creates a task directory

3. **Context Setup**:
   - `PipelineContext` is created with task ID and artifact manager
   - Input parameters are added to context
   - AI provider is configured if specified

4. **DAG Execution (Orchestrated by `DAGExecutor` collaborating with its components)**:
   - **Validation (`DAGValidator`)**: The `DAGExecutor` first uses the `DAGValidator` to parse the pipeline's `StepConfig` list, build an internal representation of dependencies (including conditional ones), and check for structural issues like cycles. If validation fails, execution stops.
   - **State Initialization (`DAGState`)**: A `DAGState` object is initialized to track the status (pending, running, completed, failed, skipped) of each step, as well as overall pipeline execution timings.
   - **Enhanced Context (`EnhancedContext`)**: If connections are enabled, the `DAGExecutor` (using `ConnectionResolver`) creates an `EnhancedContext` which holds the `connection_map` for resolving data flow between steps.
   - **Scheduling Loop**: The `DAGExecutor` enters a loop:
     - It queries `DAGState` (which consults parsed dependencies) to identify steps that are "ready" to run (all non-conditional dependencies met, and for conditional dependencies, the parent conditional step has completed with the required outcome).
     - If no steps are ready and no tasks are currently running, the pipeline either completes successfully, or if steps are still pending without a path to execution (e.g., unmet conditions), it may complete with skipped steps or indicate a stall.
     - For each ready step, an `asyncio.Task` is created.
   - **Concurrency**: A `Semaphore` within `DAGExecutor` limits the number of concurrently executing tasks.
   - **Progress Reporting**: As steps change state (running, completed, failed), `DAGExecutor` reports progress via a callback, which updates `TaskManager`.

5. **Step Execution (Regular Plugin Step)**:
   - **Input Resolution (`PluginInputResolver`)**: For a ready step, `DAGExecutor` calls `PluginInputResolver`. This component prepares the arguments for the plugin's `run` method. It uses the `EnhancedContext` (if connections are active) to fetch values from connected upstream steps and falls back to the general context for other inputs. It handles Pydantic model instantiation if the plugin is modern.
   - **Plugin Invocation (`PluginInvoker`)**: `DAGExecutor` then calls `PluginInvoker`, passing the plugin instance, the prepared inputs/payload, the context, and a flag indicating if it's a modern Pydantic-style call. The `PluginInvoker` executes the plugin's `run` method (either `run(inputs, context)` or `run(context)`).
   - **Output Handling (`PluginOutputHandler`)**: After the plugin's `run` method returns, `DAGExecutor` calls `PluginOutputHandler`. This component takes the raw plugin output (e.g., a Pydantic model, a dictionary), processes it (e.g., `model_dump()` if Pydantic), and merges the result back into the `PipelineContext` (specifically, `EnhancedContext._data`) so downstream steps can access it.
   - **Artifact Saving**: Plugins call `context.save_artifact()` internally during their `run` method to save files. These are recorded in the context.
   - **State Update (`DAGState`)**: `DAGExecutor` updates the step's status in `DAGState` to completed or failed, along with any error information and saved artifacts.

6. **Loop Handling (`LoopExecutionStrategy`)**:
   - If a step has a `loop_config`, `DAGExecutor` delegates its execution to `LoopExecutionStrategy`.
   - `LoopExecutionStrategy` manages the iteration logic (collection, count, or condition-based).
   - For each iteration, it typically sets up an iteration-specific context (e.g., adding `current_item`, `loop_index`) and often invokes a new, nested `DAGExecutor` instance to execute the loop's body steps with this iteration context.
   - It handles `fail_fast` behavior and accumulates results or updates context as defined by the loop configuration.
   - Once all iterations are complete (or the loop terminates), control returns to the parent `DAGExecutor`.

7. **Task Completion**:
   - All steps are marked as completed or failed
   - Final status is recorded in task history
   - CLI reports successful completion

## 4. Error Handling

The system provides robust error handling:
- Step-level retry logic with configurable attempts
- Critical vs non-critical failures (`fail_on_error`)
- Detailed error recording in task history
- Progress reporting with error messages
- Loop `fail_fast` option for early termination
- Graceful shutdown with signal handling

## 5. Testing Strategy

Tests cover:
- Unit tests for each component
- Integration tests for pipelines
- Mock plugins for testing
- Artifact cleanup in tests
- Progress reporting verification
- Provider mocking for AI services

## 6. UML System Architecture Diagram

```mermaid
classDiagram
    direction TB
    
    %% CLI Components
    class CLI {
        +main()
    }

    class TyerApp {
        +add_typer(command: Typer)
    }

    class PipelineCommands {
        +list_pipelines()
        +show_pipeline()
        +run_pipeline()
        +history()
        +export_task()
    }

    class PipelineExecutor {
        +execute(pipeline: PipelineDefinition, params: Dict) : Tuple[bool, str]
        -_execute_async(pipeline: PipelineDefinition, params: Dict) : None
        +close() : None
    }
    
    %% Core Components
    class DependencyContainer {
        -_config: Dict
        -_instances: Dict
        +get_pipeline_registry(): PipelineRegistry
        +get_step_registry(): StepRegistry
        +get_task_manager(): TaskManager
        +get_artifact_manager(): ArtifactManager
        +get_service_registry(): ServiceRegistry
        +get_orchestrator(): PipelineOrchestrator
    }

    class TaskManager {
        +create_task(pipeline_id: str, params: Dict): str
        +get_task_dir(task_id: str): Path
        +get_task_history(): List[Dict]
        +update_step_progress(task_id: str, step_name: str, status: str): void
    }

    class ArtifactManager {
        -base_dir: Path
        +save_artifact(task_id: str, name: str, content: Any): Path
        +get_artifact_path(task_id: str, name: str): Path
        +get_task_dir(task_id: str): Path
    }

    class ServiceRegistry {
        +register_provider(provider_id: str, provider_class: Type): void
        +get_chat_provider(provider_id: Optional[str]): ChatProvider
    }

    class ChatProvider {
        +supported_models: List[str]
        +async chat(messages: List[Dict], model: Optional[str]): Dict
        +async complete(prompt: str, model: Optional[str]): str
        +async embed(text: str, model: Optional[str]): List[float]
    }

    class PipelineOrchestrator {
        +run_pipeline(pipeline_id: str, context: PipelineContext): void
        +set_progress_callback(callback: Callable): void
    }

    class PipelineDefinition {
        +id: str
        +name: str
        +description: str
        +params: List[ParamDefinition]
        +steps: List[StepConfig]
    }

    class StepConfig {
        +name: str
        +plugin: str
        +depends_on: List[str]
        +fail_on_error: bool
        +config: Dict
        +loop_config: Optional[LoopConfig]
    }

    class LoopConfig {
        +body: List[StepConfig]
        +collection: Optional[str]
        +count: Optional[int]
        +condition: Optional[str]
    }

    class PluginBase {
        +InputModel: Type[BaseModel]
        +OutputModel: Type[BaseModel]
        +ConfigModel: Type[BaseModel]
        +async run(inputs: BaseModel, context: PipelineContext): BaseModel
        +async run(context: PipelineContext): Any %% Legacy
    }

    class PipelineContext {
        +task_id: str
        +artifact_manager: ArtifactManager
        +__getitem__(key: str): Any
        +__setitem__(key: str, value: Any): void
        +save_artifact(name: str, content: Any): Path
        +get_provider(): ChatProvider
    }
    class EnhancedContext {
      %% Inherits PipelineContext
      +connection_map: Dict
      +get_step_input(step_name: str): Dict
    }
    PipelineContext <|-- EnhancedContext

    class DAGExecutor {
        +max_concurrent_steps: int
        +set_progress_callback(callback: Callable): void
        +async executeDAG(context: PipelineContext, steps: List[StepConfig]): void
    }

    class DAGValidator {
        +validate_steps(steps: List[StepConfig]): Dict
        +parse_dependency(dep_str: str): ParsedDependency
        +has_cycle(graph: Dict): bool
    }
    class DAGState {
        +mark_step_running(step_name: str): void
        +mark_step_completed(step_name: str, artifacts: List): void
        +mark_step_failed(step_name: str, error: Exception): void
        +mark_step_skipped(step_name: str): void
        +is_step_ready(step_name: str, dependencies: Dict): bool
        +get_remaining_steps(): Set[str]
    }
    class LoopExecutionStrategy {
        +async execute_loop(context: PipelineContext, step: StepConfig): void
    }
    class PluginInputResolver {
        +async resolve_inputs(plugin_instance: PluginBase, step_config: StepConfig, context: EnhancedContext): Any
    }
    class PluginInvoker {
        +async invoke(plugin: PluginBase, context: PipelineContext, inputs: Any, is_modern_call: bool, step_name: str): Any
    }
    class PluginOutputHandler {
        +async handle_output(raw_plugin_output: Any, plugin_instance: PluginBase, step: StepConfig, context: EnhancedContext): void
    }

    class StepRegistry {
        +register(name: str, plugin_class: Type[PluginBase]): void
        +getPlugin(name: str): PluginBase
        +get_plugin_class(name: str): Type[PluginBase]
    }

    class PipelineRegistry {
        +register(pipeline: PipelineDefinition): void
        +get(id: str): PipelineDefinition
        +get_all(): Dict[str, PipelineDefinition]
    }

    class PipelineBuilder {
        +build_plugin_graph(input_type: str, output_types: Set[str]): Dict
    }

    %% Relationships
    CLI --> TyerApp : creates
    TyerApp --> PipelineCommands : registers
    PipelineCommands --> PipelineExecutor : uses
    PipelineExecutor --> PipelineOrchestrator : calls

    DependencyContainer --> PipelineRegistry : provides
    DependencyContainer --> StepRegistry : provides
    DependencyContainer --> TaskManager : provides
    DependencyContainer --> ArtifactManager : provides
    DependencyContainer --> ServiceRegistry : provides
    DependencyContainer --> PipelineOrchestrator : provides

    PipelineOrchestrator --> DependencyContainer : uses
    PipelineOrchestrator --> DAGExecutor : delegates execution
    PipelineDefinition --> StepConfig : contains
    StepConfig --> LoopConfig : may have

    DAGExecutor --> StepRegistry : uses
    DAGExecutor --> DAGValidator : uses
    DAGExecutor --> DAGState : uses
    DAGExecutor --> LoopExecutionStrategy : uses
    DAGExecutor --> PluginInputResolver : uses
    DAGExecutor --> PluginInvoker : uses
    DAGExecutor --> PluginOutputHandler : uses
    DAGExecutor --> PipelineContext : (operates on)
    DAGExecutor ..> EnhancedContext : (often operates on)
    
    PluginInputResolver ..> EnhancedContext : reads from
    PluginInvoker --> PluginBase : invokes .run()
    PluginInvoker ..> PipelineContext : passes to plugin
    PluginOutputHandler ..> EnhancedContext : writes to
    LoopExecutionStrategy ..> DAGExecutor : (may create nested)
    LoopExecutionStrategy ..> PipelineContext : uses

    PluginBase ..> PipelineContext : reads/writes
    PipelineContext --> ArtifactManager : uses
    PipelineContext --> ChatProvider : accesses
    TaskManager --> ArtifactManager : uses
    ServiceRegistry --> ChatProvider : provides

    PipelineBuilder --> StepRegistry : uses plugins from
```

## 7. Future Enhancements

Planned or potential improvements:
- Distributed execution across machines
- Enhanced pipeline visualization tools
- Resource management for heavy compute tasks
- Improved caching and task deduplication
- Extended provider abstractions for more AI services
- Web interface for pipeline management
- Live step output streaming
- More sophisticated retry and error policies
- Integration with existing workflow systems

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
