Below is a description of a task that needs to be completed.

---

Below is a **detailed** reasoning process, plus an **expanded plan** that addresses your questions about **where** to generate the task UUID (a "task_id") and **how** to integrate it with the pipeline execution flow (context, artifacts, CLI, etc.).

---

# 1. **Where to Generate the `task_id`?**

You've identified **three** possible locations:

1. **CLI's `run_pipeline()`** function (currently used).  
2. **`AVCTContext`** constructor.  
3. **A new `TaskManager`** class, integrated into `DependencyContainer`.  

**Recommendation**: **Use a new `TaskManager`** for generating and tracking UUID-based task IDs, then pass that ID into `AVCTContext`.

### Why TaskManager?

- **Single Responsibility**: The class can handle:
  - Generating UUID  
  - Creating a new directory for artifacts  
  - Maintaining task history (optional)  
  - Possibly providing "task metadata" (params, creation time, pipeline used, etc.)  

- **Location**: Because `DependencyContainer` typically creates or returns all core services, it's natural to have:
  ```python
  class DependencyContainer:
      ...
      self._task_manager = TaskManager(base_dir)
      ...
      def get_task_manager(self) -> TaskManager:
          return self._task_manager
  ```
  
- **Integration**: The CLI (or orchestrator) can do `task_manager.create_task(...)`, returning `task_id`. Then the pipeline uses that ID for artifact paths.  

**Conclusion**: This approach fosters a clear separation of concerns: 
- **Task Manager** → tasks & their IDs/metadata.
- **Context** → ephemeral pipeline data structure.

---

# 2. **Detailed Plan for Each Fix**

Below is a step-by-step outline of how to implement:

1. **Task ID Management** (with `TaskManager`)  
2. **Smart Plugin Discovery** (remove "source.video_download" references)  
3. **Artifact Organization** (storing everything under `artifacts/<task_id>/`)  

We'll also highlight how to integrate it with the **mermaid flow** you provided and how to keep everything consistent.

---

## 2.1. **Task ID Management with TaskManager**

### 2.1.1. Create `avct/task_manager.py`

```python
# avct/task_manager.py

import uuid
import os
import json
from pathlib import Path
from typing import Dict, Any

class TaskManager:
    def __init__(self, base_dir: str):
        self.base_dir = Path(base_dir)
        self.history_file = self.base_dir / "task_history.json"
        # Optional: load existing history if you want

    def create_task(self, pipeline_id: str, params: Dict[str, Any]) -> str:
        """
        Generates a new UUID-based task_id, creates the directory,
        and records metadata in a task history file if desired.
        Returns the new task_id (UUID).
        """
        new_task_id = str(uuid.uuid4())
        task_dir = self.base_dir / new_task_id
        task_dir.mkdir(parents=True, exist_ok=True)

        # Build a metadata record (optional)
        record = {
            "task_id": new_task_id,
            "pipeline_id": pipeline_id,
            "params": params,
            "created_at": ... # e.g. str(datetime.utcnow())
        }

        # (Optional) Append to task_history.json
        self._append_history_record(record)

        return new_task_id

    def _append_history_record(self, record: Dict[str, Any]) -> None:
        # You can implement a small JSON-based store for now
        history_data = {"tasks": {}}
        if self.history_file.exists():
            with open(self.history_file, "r", encoding="utf-8") as f:
                history_data = json.load(f)
        # Insert record
        task_id = record["task_id"]
        history_data["tasks"][task_id] = record
        with open(self.history_file, "w", encoding="utf-8") as f:
            json.dump(history_data, f, indent=2)
```

### 2.1.2. Integrate `TaskManager` into `DependencyContainer`

```python
# avct/dependency_container.py
from .task_manager import TaskManager

class DependencyContainer:
    def __init__(self, config: Optional[Dict] = None):
        self._config = config or {}
        artifacts_dir = self._config.get('artifacts_dir', os.path.join(os.getcwd(), 'artifacts'))
        
        # Create TaskManager
        self._task_manager = TaskManager(artifacts_dir)
        
        # Create ArtifactManager as usual
        self._artifact_manager = ArtifactManager(artifacts_dir)
        self._openai_client = OpenAIClient(api_key=self._config.get('openai_api_key', 'mock-key'))
        self._step_registry = StepRegistry(self)

    def get_task_manager(self) -> TaskManager:
        return self._task_manager
```

### 2.1.3. Modify the CLI to Use TaskManager

```python
# avct/cli.py

def run_pipeline(pipeline_name: str, param_values: Dict[str, Any], container: DependencyContainer) -> None:
    # 1. Get TaskManager
    task_manager = container.get_task_manager()

    # 2. Generate task_id
    task_id = task_manager.create_task(pipeline_name, param_values)
    
    # 3. Create Context with that task_id
    context = AVCTContext(task_id=task_id, artifacts_dir=container.get_artifact_manager().base_dir)
    # or artifacts_dir = os.path.join(container.get_artifact_manager().base_dir, task_id)
    # but typically AVCTContext also uses the same base dir; your design might vary.

    # 4. Insert param_values into context
    for k, v in param_values.items():
        context[k] = v

    # 5. Do everything else: orchestrator, pipeline, run
    orchestrator = PipelineOrchestrator(container)
    pipeline_def = orchestrator.pipeline_definitions[pipeline_name]
    asyncio.run(orchestrator.runPipeline(context, pipeline_def))
```

**Note**: 
- The `AVCTContext` currently has `task_id` inside, so `artifact_manager.save_artifact(...)` will typically store artifacts under `base_dir / task_id`. That's the ideal approach.  
- If you want each plugin to store artifacts in `base_dir / task_id / <whatever>`, then inside `AVCTContext` or `ArtifactManager`, ensure we incorporate `task_id` in the path.  
- If you want to store them at exactly `base_dir / <task_id>`, you might pass the full path `os.path.join(artifacts_dir, task_id)` to the `AVCTContext` as the `artifacts_dir`.  

### 2.1.4. Make Sure `AVCTContext` Uses the Right Path

Right now, `AVCTContext` does:

```python
class AVCTContext:
    def __init__(self, task_id: str, artifacts_dir: str):
        self.task_id = task_id
        self.artifact_manager = ArtifactManager(artifacts_dir)
    ...
```

**We want**: `artifacts_dir/<task_id>` as the actual path.

So in `cli.py` (where we do `context = AVCTContext(task_id=task_id, artifacts_dir=...)`), we can do:

```python
task_dir = os.path.join(container.get_artifact_manager().base_dir, task_id)
context = AVCTContext(task_id=task_id, artifacts_dir=task_dir)
```

Hence, all artifact saving goes under `task_dir`. Each plugin's call to `context.save_artifact(...)` is placed in that directory.

---

## 2.2. **Smart Plugin Discovery**

### 2.2.1. Build a "recursive scanning" system

**File**: `avct/plugin_discovery.py`

```python
import importlib
import os
import pkgutil
from pathlib import Path
from typing import Dict, Type
from .plugins.plugin_base import PluginBase

class PluginDiscovery:
    def __init__(self, plugin_root: Path):
        self.plugin_root = plugin_root

    def discover_plugins(self) -> Dict[str, Type[PluginBase]]:
        plugin_map = {}
        # Recursively walk the directory
        for importer, modname, ispkg in pkgutil.walk_packages(path=[str(self.plugin_root)]):
            if ispkg:
                continue
            full_module_name = f"avct.plugins.{modname}"
            
            # import the module
            module = importlib.import_module(full_module_name)
            
            # scan for plugin classes
            for attr_name in dir(module):
                attr = getattr(module, attr_name)
                if isinstance(attr, type) and issubclass(attr, PluginBase) and attr is not PluginBase:
                    # generate a name for the plugin, e.g. "video_download"
                    plugin_name = attr.__name__.replace("Plugin", "").lower()
                    plugin_map[plugin_name] = attr
        return plugin_map
```

### 2.2.2. Update StepRegistry

```python
# step_registry.py
from .plugin_discovery import PluginDiscovery

class StepRegistry:
    def __init__(self, container: Any):
        self._container = container
        self._plugins = {}
        self.discover_and_register()

    def discover_and_register(self):
        from pathlib import Path
        plugin_root = Path(__file__).parent / "plugins"
        discovery = PluginDiscovery(plugin_root)
        discovered = discovery.discover_plugins()
        for plugin_name, plugin_class in discovered.items():
            # optionally handle collisions or custom naming
            self.register_plugin(plugin_name, plugin_class)

    # ...
```

### 2.2.3. Remove "source.video_download" references in pipeline YAML

Now you can do:

```yaml
steps:
  - name: download
    plugin: video_download
    ...
```

### 2.2.4. Handle collisions or backward compatibility

If you previously used "source.video_download", you could keep a small dictionary in `StepRegistry` that maps old name → new name. Or store them in the YAML as:

```yaml
    depends_on: []
plugin: video_download  # simpler
```

---

## 2.3. **Artifact Organization**

### 2.3.1. Using `task_id` for directories

1. **`TaskManager`**: Creates a top-level directory for each task.  
2. **`AVCTContext`**: For the pipeline, we pass `artifacts_dir = <base>/task_id`.  
3. **`ArtifactManager`**: Already receives a `base_dir`, e.g. `~/backend2/artifacts/<task_id>`.  

Hence each plugin stores artifacts in the correct folder automatically:

```python
# context.py
class AVCTContext:
    def __init__(self, task_id: str, artifacts_dir: str):
        self.task_id = task_id
        self.artifact_manager = ArtifactManager(artifacts_dir)
        ...
```

### 2.3.2. Create "lookup table" for params → task_id

Within `TaskManager`, we're storing a record with `params`. That can be used to search for tasks. For example:

```python
def find_task_by_params(self, pipeline_id: str, param_key: str, param_value: str) -> Optional[str]:
    # Load task_history.json, iterate tasks, find a match
    # Return the first matching task_id or None
```

**Or** you can store a separate mapping. But overall, the simplest approach is to keep all tasks in `task_history.json` keyed by `task_id`.

---

## 3. **Where is the Best Place to Generate `task_id`?**

**Direct Answer**: The best approach is to do it as early as possible, **before** pipeline execution, e.g. in the CLI or in `Orchestrator.runPipeline`. Since you want every run of the pipeline (not just CLI runs) to have a unique ID, it's best in a **central location** that's guaranteed to be invoked any time a new pipeline run is triggered.

**Hence**: If you want to allow non-CLI usage (like a web service hooking directly into your orchestrator), then you might put it in the orchestrator:

   ```python
# orchestrator.py
class PipelineOrchestrator:
    def runPipeline(self, pipeline_id, param_values):
        task_manager = self._container.get_task_manager()
        task_id = task_manager.create_task(pipeline_id, param_values)
        context = AVCTContext(task_id=task_id, artifacts_dir=task_manager.base_dir / task_id)
        ...
```

**But** if you only run pipelines from the CLI, you can do it there.

---

## 4. **In-Depth Plan for the Requested Fixes**

Below is a **merged** plan specifically addressing your final question:

1. **Create `TaskManager`**:
   - `avct/task_manager.py` with methods `create_task(...)`, `_append_history_record(...)`, optional `find_task_by_params(...)`.

2. **Integrate into `DependencyContainer`**:
   - `self._task_manager = TaskManager(artifacts_dir)`.
   - `def get_task_manager(): return self._task_manager`.

3. **Generate the `task_id`**:
   - Option A: In **CLI** (`run_pipeline`) calls `task_id = container.get_task_manager().create_task(pipeline_name, param_values)`.  
   - Option B: In **Orchestrator** if you want non-CLI usage.  

4. **Use `task_id`** in `AVCTContext`:
   - `context = AVCTContext(task_id, os.path.join(artifacts_dir, task_id))`.  

5. **Plugin Discovery**:
   - Create `plugin_discovery.py` for recursively scanning plugin folders.  
   - In `StepRegistry`, remove hard-coded references to `source./transform.`, rely on discovered plugin classes.  
   - Short plugin names in pipeline YAML, e.g. `video_download`.  

6. **Artifact Organization**:
   - Each pipeline run has its own directory: `artifacts/<task_id>/...`.  
   - If you want to store the pipeline's or plugin's name in the path, that's optional.  
   - The final "lookup table" is simply your `task_history.json` for searching by param.  

7. **Test**:
   - Add a test to check `TaskManager` generates unique IDs, creates directories.  
   - Add integration test verifying that a pipeline run with a param leads to a new directory with `video.mp4`, `video_metadata.json`, etc.  
   - Possibly test "smart plugin discovery" by adding a new plugin and verifying the registry picks it up automatically.

---

## 5. **Conclusion / Best Approach**

1. **Yes**, create a new `TaskManager` that's used by the orchestrator or CLI to generate the `task_id`.  
2. **Yes**, store all artifacts under `artifacts/<task_id>/`. This ensures each run is self-contained.  
3. **Yes**, maintain a "history" JSON if you want to find tasks by param.  
4. **Yes**, do **plugin discovery** so you can just type "video_download" in the YAML instead of "source.video_download".  

**That's** the best approach. It is **decoupled** from the CLI but also ensures that **any** user of your pipeline code—CLI or otherwise—can have a unique `task_id` and artifact location. 

**Final**: 
- Keep it simple by hooking `TaskManager` calls at the earliest point of pipeline creation (CLI or orchestrator). 
- If you want to allow programmatic usage outside the CLI, **the orchestrator** might be the best place to generate the ID. 
- If your usage is purely CLI, generating it in the CLI is enough. 

Either way, you ensure that the **`task_id`** is **set** and everything else references it.

---

## Progress Update: (must be completed after each update)

## Completed Changes: (must be completed after each update)

## Additional Improvements: (must be completed after each update)

## Learnings and Notes: (must be completed after each update)

# Task: Improve Plugin Organization, Parameter Definitions, and Step Behavior

## Overview
-

## Progress (2024-03-21)
- Renamed `critical` to `fail_on_error` for better clarity
- Created `source/` and `transform/` directories to distinguish "start node" plugins
- Added comprehensive docstrings to all plugins documenting context keys
- Added pipeline parameter definitions and validation in orchestrator
- Added progress reporting during pipeline execution
- Created TaskManager for UUID-based task ID generation and management
  - Implemented task directory creation and history tracking
  - Added task lookup by parameters
  - Integrated with DependencyContainer
  - Added comprehensive test coverage

## Next Steps
1. Implement smart plugin discovery
2. Organize artifacts under task-specific directories
3. Consider more parameter types and enhance validation
4. Add more test cases for edge cases in progress reporting

### Learnings & Notes
- Documentation: Clear docstrings help understand plugin requirements
- Default Values: Consider providing sensible defaults where possible
- Import Structure: Keep imports organized and use absolute paths
- Symlinks: Use symlinks to avoid duplicate files
- Parameter Validation: Validate early and provide clear error messages
- Progress Reporting: Make it optional and configurable
- Task Management: 
  - Use UUIDs for unique task identification
  - Store task metadata for traceability
  - Organize artifacts by task for better isolation
  - Enable task lookup by parameters for reuse
