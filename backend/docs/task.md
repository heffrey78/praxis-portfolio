Below is a description of a task that needs to be completed.

---

Below is a **single comprehensive plan** covering:

1. **Building a new "Run Dynamic Pipeline" endpoint** that supports toggles/flags.
2. **Running** those pipelines in an **asynchronous**/background manner to handle long-running tasks.
3. **Polling** a status endpoint (or GraphQL query) for progress.
4. Optionally including a GraphQL mutation (if desired).

It lists which files to create or modify, a recommended directory structure, an incremental strategy for implementation, and testing tips.

---

## 1. High-Level Strategy

1. **Create a new endpoint** (`POST /v1/pipelines/run`) or GraphQL mutation (`runDynamicPipeline`) that accepts:
   - A `base_pipeline` string
   - Toggles/flags (`structuredOverview`, `sections`, `qaGeneration`, etc.)
   - Possibly any param needed for the pipeline (`url`, `whisperModel`, etc.).
2. **Immediately store** the pipeline run request in a "Task Manager" or queue, returning a `task_id` plus an initial `status` (e.g., `"queued"`).
3. **Run the pipeline** in a **background** job (Celery/RQ worker or FastAPI's internal background tasks). 
4. The user polls a separate `GET /v1/pipelines/status/{task_id}` (or uses GraphQL queries) to check if the pipeline is `"running"`, `"completed"`, or `"failed"`.
5. If needed, you can skip certain steps in the pipeline using the toggles, or dynamically build a new pipeline definition.

This approach keeps the user's browser from hanging for many minutes and provides a nice "Task ID" model for the UI.

---

## 2. Files to Add or Modify

Here's the recommended set of additions or changes, reflecting your current code structure:

1. **`src/api/pipeline_run.py` (New)**  
   - A **router** file for the new REST endpoints:
     - `POST /v1/pipelines/run` (non-blocking)
     - `GET /v1/pipelines/status/{task_id}` (polling endpoint)
   - An optional `GET /v1/pipelines/events/{task_id}` if you want SSE in the future.

2. **`src/graphql/pipeline_mutations.py` (New or Updated)**  
   - If you use GraphQL, define a `runDynamicPipeline` mutation and maybe `pipelineStatus` query.  
   - Or incorporate directly into `schema.py` if your structure is different.

3. **`tests/api/test_pipeline_run.py` (New)**  
   - Test the REST endpoints (both "submit pipeline run" and "status poll").

4. **`tests/graphql/test_pipeline_mutations.py` (New)**  
   - If you have GraphQL, test the new mutation and status queries.

5. (Potentially)**`src/core/dependency_container.py`** or `pipeline_registry.py`  
   - Ensure you can fetch the "base pipeline" by ID (e.g. `"youtube_full_analysis"`).
   - Possibly add a helper to dynamically create or prune steps based on toggles.

6. **`src/core/task_manager.py`**  
   - Confirm you can store task info (`params`, `status`, `error`) and retrieve it by ID.  
   - Optionally add an `update_task_status(task_id, new_status)` method or `set_task_error(task_id, error_msg)`.

7. **Optionally** in your plugin code or orchestrator code, check the toggles in the context to skip or modify steps.

---

## 3. Directory Layout (Sample)

```
src/
  api/
    pipeline_run.py        # New or updated
    ...
  graphql/
    pipeline_mutations.py  # New or updated
    ...
  core/
    dependency_container.py
    orchestrator.py
    task_manager.py
    ...
tests/
  api/
    test_pipeline_run.py   # New
  graphql/
    test_pipeline_mutations.py
  ...
```

---

## 4. Step-by-Step Implementation & Testing

### Step A: **Create a Minimal REST Endpoint**

**File**: `src/api/pipeline_run.py`

```python
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Any
from uuid import uuid4

router = APIRouter()

class PipelineRunOptions(BaseModel):
    base_pipeline: str
    url: str
    structuredOverview: bool
    sections: bool
    qaGeneration: bool
    contentSummary: bool
    sectionSummaries: bool
    overwriteExisting: bool
    whisperModel: str = "tiny"
    languageModel: str = "gpt-4o"

@router.post("/v1/pipelines/run")
async def run_dynamic_pipeline(opts: PipelineRunOptions):
    # 1) Just echo back for now as a stub
    return {"status": "stub", "received": opts.dict()}
```

**Test** in **`tests/api/test_pipeline_run.py`**:

```python
import pytest
from fastapi.testclient import TestClient
from src.main import app

client = TestClient(app)

def test_run_dynamic_pipeline_stub():
    body = {
        "base_pipeline": "youtube_full_analysis",
        "url": "https://youtu.be/example",
        "structuredOverview": True,
        "sections": True,
        "qaGeneration": False,
        "contentSummary": True,
        "sectionSummaries": False,
        "overwriteExisting": False,
        "whisperModel": "tiny",
        "languageModel": "gpt-4o"
    }
    resp = client.post("/v1/pipelines/run", json=body)
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "stub"
    assert "received" in data
```

Check it passes, commit.

---

### Step B: **Integrate with the Pipeline Registry & Orchestrator**

In **`src/api/pipeline_run.py`**:

```python
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Any
import asyncio

from src.core.dependency_container import DependencyContainer
from src.core.task_manager import TaskManager
from src.core.context import PipelineContext

router = APIRouter()

class PipelineRunOptions(BaseModel):
    # same fields as before

@router.post("/v1/pipelines/run")
async def submit_pipeline_run(opts: PipelineRunOptions):
    container = DependencyContainer()
    pipeline_registry = container.get_pipeline_registry()
    orchestrator = container.get_orchestrator()

    base_pipeline_def = pipeline_registry.get(opts.base_pipeline)
    if not base_pipeline_def:
        raise HTTPException(status_code=404, detail="Base pipeline not found")

    # Next: create a unique task ID and store in TaskManager
    task_manager = container.get_task_manager()
    from uuid import uuid4
    task_id = str(uuid4())

    # If your TaskManager has create_task, store "queued"
    record_id = task_manager.create_task(pipeline_id=opts.base_pipeline, params=opts.dict())
    # record_id or task_id might be the same or different

    # Now spawn a background task to run it
    asyncio.create_task(_run_pipeline_in_background(record_id, opts.dict()))

    return {"task_id": record_id, "status": "queued"}


async def _run_pipeline_in_background(task_id: str, options: Dict[str, Any]):
    container = DependencyContainer()
    pipeline_registry = container.get_pipeline_registry()
    orchestrator = container.get_orchestrator()
    task_manager = container.get_task_manager()

    # Mark task as running
    task_manager.update_task_status(task_id, "running")

    base_pipeline_id = options["base_pipeline"]
    pipeline = pipeline_registry.get(base_pipeline_id)
    if not pipeline:
        task_manager.update_task_status(task_id, "failed")
        task_manager.set_task_error(task_id, "Pipeline not found")
        return

    # Build context
    context = PipelineContext(task_id=task_id, artifact_manager=container.get_artifact_manager())
    context.update(options)

    # Possibly skip steps or build a dynamic pipeline version
    # e.g. skip Q&A if options["qaGeneration"] == False

    try:
        await orchestrator.run_pipeline(pipeline.id, context)
        task_manager.update_task_status(task_id, "completed")
    except Exception as e:
        task_manager.update_task_status(task_id, "failed")
        task_manager.set_task_error(task_id, str(e))
```

Now the run is asynchronous. The HTTP response is immediate, returning `{"task_id": "...", "status": "queued"}`.

---

### Step C: **Add a Polling Endpoint**

Still in `pipeline_run.py`:

```python
@router.get("/v1/pipelines/status/{task_id}")
async def get_pipeline_status(task_id: str):
    container = DependencyContainer()
    task_manager = container.get_task_manager()

    details = task_manager.get_task_details(task_id)
    if not details:
        raise HTTPException(status_code=404, detail="Task not found")

    return {
        "task_id": details["task_id"],
        "pipeline_id": details["pipeline_id"],
        "status": details["status"],
        "error": details.get("error"),
        "params": details.get("params", {})
    }
```

**Test** that after you do a `POST /v1/pipelines/run`, you can `GET /v1/pipelines/status/{task_id}`, and see the `status` is at least `"queued"` or `"running"`.

---

### Step D: **Skipping Steps or Dynamic Build** (Optional)

If you want to skip steps based on toggles:

- **Option A**: In each plugin's `run()`, do:
  ```python
  if not context.get("qaGeneration", True):
      self.logger.info("Skipping Q&A because toggled off")
      return
  ```
- **Option B**: Programmatically remove steps from the pipeline definition:
  ```python
  new_steps = []
  for step in pipeline.steps:
      if step.plugin == "content_qa" and not options["qaGeneration"]:
          continue
      new_steps.append(step)
  pipeline.steps = new_steps
  ```
Then run that pipeline in `_run_pipeline_in_background`.

**Add** or **update** tests accordingly (e.g., check that no Q&A artifacts appear).

---

### Step E: **Add GraphQL Mutation** (If You Want GraphQL)

**File**: `src/graphql/pipeline_mutations.py`:

```python
import strawberry
from strawberry.types import Info
from pydantic import BaseModel
from typing import Optional

@strawberry.input
class RunPipelineInput:
    basePipeline: str
    url: str
    structuredOverview: bool
    sections: bool
    qaGeneration: bool
    contentSummary: bool
    sectionSummaries: bool
    overwriteExisting: bool
    whisperModel: Optional[str] = "tiny"
    languageModel: Optional[str] = "gpt-4o"

@strawberry.type
class PipelineRunPayload:
    taskId: str
    status: str

@strawberry.type
class Mutation:
    @strawberry.mutation
    async def run_dynamic_pipeline(self, info: Info, input: RunPipelineInput) -> PipelineRunPayload:
        # same logic as REST:
        container = DependencyContainer()
        pipeline_registry = container.get_pipeline_registry()
        pipeline = pipeline_registry.get(input.basePipeline)
        if not pipeline:
            # raise or return something
            return PipelineRunPayload(taskId="none", status="failed")

        # create Task, spawn background job...
        # return { "taskId": new_task_id, "status": "queued" }
        return PipelineRunPayload(taskId="some-uuid", status="queued")
```

Then integrate that mutation into your `schema.py`. Also add a `query pipelineStatus(taskId: String!)` if you want GraphQL polling. You can basically replicate the logic from the REST "/status" endpoint.

**Test** in `tests/graphql/test_pipeline_mutations.py`.

---

### Step F: **Refinements and Additional Testing**

- If you want to **expose** partial artifacts or final results, you could do:
  ```python
  @router.get("/v1/pipelines/results/{task_id}")
  async def get_pipeline_results(task_id: str):
      # load final context or artifact?
      # return them
  ```
- If you want **SSE** or **WebSockets** for real-time progress streaming, implement that in `_run_pipeline_in_background` or the orchestrator to push logs to a buffer, and a separate route to retrieve them in near-real time.
- Write additional integration tests to confirm large inputs, toggles, concurrency, etc.

---

## 5. Final Summary & Next Steps

1. **Add** `pipeline_run.py` with two main endpoints:
   - `POST /v1/pipelines/run` to queue the pipeline run asynchronously.
   - `GET /v1/pipelines/status/{task_id}` to poll for progress.
2. **Integrate** the pipeline toggles by either skipping steps in the pipeline or controlling logic in each plugin.
3. **Return** a `task_id` immediately so the UI doesn't hang.
4. (Optional) Add a GraphQL `runDynamicPipeline` mutation and `pipelineStatus` query.
5. **Test** thoroughly with `pytest`:
   - Simple test for the "stub"
   - Then hooking up to real pipeline runs
   - Then skipping logic or toggles
   - Possibly an integration test that sleeps while the pipeline runs to confirm it can handle 10-minute tasks

By doing this incrementally and writing unit tests at each stage, you'll maintain a stable, well-tested codebase and provide an excellent user experience for these long pipeline processes.

---

## Completed Changes:
- Created initial `src/api/pipeline_run.py` with `PipelineRunOptions` model and stub endpoint
- Created `src/tests/api/test_pipeline_run.py` with basic test for the stub endpoint
- Added pipeline router to main FastAPI app in `src/main.py`
- Fixed test client configuration in `conftest.py` to use correct host header
- Successfully implemented Step A with a minimal working endpoint that accepts configuration options and returns a stub response
- Added comprehensive OpenAPI documentation to the endpoint and model using FastAPI's built-in support
- Enhanced the PipelineRunOptions model with detailed field descriptions and examples
- Added proper response model typing and documentation
- Integrated with existing task tracking system:
  - Added `PipelineStatusResponse` model that matches existing task details format
  - Added `/v1/pipelines/status/{task_id}` endpoint that uses existing `TaskManager.get_task_details`
  - Removed redundant status tracking code in favor of core system's functionality
  - Added support for both full UUID and short task ID lookup
  - Added tests for task status tracking and error handling
- Implemented plugin toggle functionality:
  - Added toggle support in `MockContentQAPlugin` and `MockSummaryPlugin`
  - Created comprehensive tests in `test_plugin_toggles.py` to verify toggle behavior
  - Added parameter validation for toggle flags
  - Ensured plugins handle disabled state appropriately (empty list/string)
  - Added test coverage for all toggle combinations
- Implemented standardized toggle handling (Step D):
  - Created `TogglePluginMixin` base class for toggle-aware plugins
  - Added support for automatic toggle state checking
  - Standardized disabled value handling
  - Added validation for toggle name definition
  - Implemented proper inheritance from `PluginBase`
  - Added comprehensive test coverage for toggle functionality
- Created `src/graphql/pipeline_mutations.py` with:
  - `PipelineRunInput` and `PipelineRunPayload` types
  - `run_dynamic_pipeline` mutation for executing pipelines
  - `pipeline_status` query for checking task status
- Updated `src/graphql/schema.py` to include pipeline mutations and queries
- Added comprehensive tests in `src/tests/graphql/test_pipeline_mutations.py`

## Additional Improvements:
- Could add more test cases for concurrent pipeline runs
- Could add rate limiting for the endpoint
- Could add authentication/authorization checks
- Could add a WebSocket endpoint for real-time progress updates using existing progress tracking
- Could add endpoint to retrieve pipeline artifacts using existing artifact manager
- Could add endpoint to cancel running pipelines
- Could add bulk status check endpoint for multiple task IDs
- Could add test cases for plugin error handling during toggle state changes
- Could add performance tests for toggled vs non-toggled execution
- Could add validation for interdependent toggles
- Could add toggle state persistence in task history
- Could add toggle configuration validation at pipeline definition time
- Could add toggle state reporting in task status
- Could add toggle inheritance for dependent steps
- Could add dynamic toggle documentation generation

## Learnings and Notes:
- FastAPI's TrustedHostMiddleware requires proper host header configuration in test clients
- Using `httpx.AsyncClient` with `ASGITransport` is the recommended way to test FastAPI applications
- The test environment needs to match the allowed hosts in settings
- Keeping the initial implementation minimal helps establish a working foundation
- Following the step-by-step approach from task.md helps maintain focus and progress
- Test-driven development helped identify and fix configuration issues early
- FastAPI's OpenAPI integration makes it easy to add comprehensive API documentation
- Using Pydantic's Field class helps provide better documentation and validation
- Following development.md guidelines for documentation improves code maintainability
- The existing task tracking system provides robust functionality:
  - Automatic task status transitions through the orchestrator and DAG executor
  - Detailed progress tracking with timing information
  - Built-in error handling and status updates
  - Support for task history and artifact management
- Mocking background tasks in tests is essential to prevent actual pipeline execution
- Using short task IDs (first 8 characters) improves UX while maintaining uniqueness
- The core system's progress tracking through StepProgress objects provides rich execution details
- Plugin toggle implementation learnings:
  - Direct plugin testing is more effective than testing through orchestrator
  - Boolean parameter validation is important for type safety
  - Empty results ([] or "") are good indicators of disabled functionality
  - Toggle flags should default to True for backward compatibility
  - Parameter validation should happen before plugin execution
  - Mock plugins are effective for testing toggle behavior
  - Separating toggle logic from core plugin functionality improves maintainability
- Toggle standardization learnings:
  - Using a base class promotes consistent toggle behavior
  - Automatic toggle state checking reduces code duplication
  - Standardized disabled values improve predictability
  - Proper inheritance hierarchy is crucial for plugin functionality
  - Type descriptions are essential for plugin validation
  - Toggle name validation prevents configuration errors
  - Default-enabled behavior maintains backward compatibility

NEVER REMOVE THIS!!!
========================================
Always follow these steps

1. Review the plan from previous iteration
2. Make the minimum changes needed for the current step
3. Run the tests to verify the changes
4. Update @task.md based on what was done, updating the sections for Completed Changes and Additional Improvements and Learnings and Notes
========================================