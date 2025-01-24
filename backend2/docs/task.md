Below is a description of a task that needs to be completed.

---
Below is a high-level **code review** and **refactoring proposal** focusing on **developer ergonomics**, **simplicity**, and **extensibility**. For each recommendation, I have added references to specific files or sections of the codebase (e.g., [`avct/core/dag_executor.py`](../blob/main/avct/core/dag_executor.py)) and documentation (e.g., [`docs/development.md`](../blob/main/docs/development.md)).



## 2. Remove Hardcoded Plugin Names in `__init__.py` Registrations

### Observed Issue
- In [`avct/plugins/__init__.py`](../blob/main/avct/plugins/__init__.py), plugins like `source.video_download` or `source.web_scrape` are hard-registered with names including the folder prefix (e.g., `"source.web_scrape"`).  
- Meanwhile, the **PluginDiscovery** class ([`avct/core/plugin_discovery.py`](../blob/main/avct/core/plugin_discovery.py)) also attempts to discover plugins dynamically.

### Proposed Improvement
1. **Rely fully on PluginDiscovery** to pick up plugins from the `plugins/` directory.  
2. In tests or advanced scenarios, register plugins manually only if we need to *override* or *mock* them.  

**Benefits**  
- You avoid double registration or naming mismatches.  
- Makes the code simpler: new plugins become discoverable just by putting a file in `plugins/`.  
- Fewer places to update or debug plugin loading.

**References**  
- **Code**: [`avct/plugins/__init__.py`](../blob/main/avct/plugins/__init__.py) vs [`avct/core/plugin_discovery.py`](../blob/main/avct/core/plugin_discovery.py).  
- **Docs**: "Plugin Discovery" in [`docs/development.md`](../blob/main/docs/development.md#plugin-system).

---

## 3. Unify Plugin Configuration (Avoid `config` + Named Args)

### Observed Issue
- Many plugins (e.g., [`avct/plugins/source/video_download.py`](../blob/main/avct/plugins/source/video_download.py), [`avct/plugins/transform/audio_extract.py`](../blob/main/avct/plugins/transform/audio_extract.py)) accept both a `config` dict **and** individual constructor parameters like `mock_mode`, `video_format`, etc.  
- The code often re-checks `config` overrides, which leads to repetitious logic.

### Proposed Improvement
1. **Standardize** a constructor pattern for plugins, as discussed in [`docs/development.md`](../blob/main/docs/development.md#plugin-constructor-pattern).  
2. Use a single entry (a `@dataclass` or dictionary) for plugin config:
   ```python
   @dataclass
   class VideoDownloadConfig:
       mock_mode: bool = False
       video_format: str = "best"
   
   class VideoDownloadPlugin(PluginBase):
       def __init__(self, openai_client=None, artifact_manager=None, config=None):
           super().__init__(openai_client, artifact_manager, config)
           # Instead of separate logic, parse once:
           self.cfg = VideoDownloadConfig(
               mock_mode=config.get("mock_mode", False),
               video_format=config.get("video_format", "best")
           )
   ```

**Benefits**  
- Clear, consistent plugin construction.  
- Easier to test or override config (just pass a single dict).  
- Declared structures reduce errors (typos, missing overrides).

**References**  
- **Code**: Look at patterns in [`video_download.py`](../blob/main/avct/plugins/source/video_download.py) vs [`audio_extract.py`](../blob/main/avct/plugins/transform/audio_extract.py).  
- **Docs**: "Plugin Development Guidelines" in [`docs/development.md`](../blob/main/docs/development.md#plugin-development-guidelines).

---

## 4. Normalize Parameter/Context Access in Plugins

### Observed Issue
- Some plugins do a quick `if "video_url" not in context: raise ValueError("...")`, while others do `self.validate_requirements(context)` or rely on manual checks.  
- There's a built-in plugin-level mechanism (`requirements: List[str]` in `PluginBase`), but not all plugins consistently use it.

### Proposed Improvement
1. **Leverage** the `requirements` field on each plugin class.  
2. In the base class's `validate_requirements()`, check for missing context keys and raise a standard error.  
3. Remove manual `if "xyz" not in context` checks in each plugin; rely on the standardized approach.

**Benefits**  
- **Uniform** error messages and handling for missing inputs.  
- Reduces repeated "missing param" logic.  
- Aligns with the documented approach in [`docs/development.md`](../blob/main/docs/development.md#functional-plugin-architecture).

**References**  
- **Code**: [`avct/plugins/plugin_base.py`](../blob/main/avct/plugins/plugin_base.py) shows `requirements` usage.  
- **Docs**: "Functional Plugin Architecture" in [`docs/development.md`](../blob/main/docs/development.md#functional-plugin-architecture).

---

## 5. Simplify or Combine `PipelineOrchestrator` and `DAGExecutor` Responsibilities

### Observed Issue
- The orchestrator (`avct/core/orchestrator.py`) and the DAG executor (`avct/core/dag_executor.py`) both handle somewhat overlapping tasks (loading steps, validating dependencies, building the DAG).  
- The orchestrator also calls "validate pipeline" logic that partially duplicates checks in `dag_executor` (like cycle detection).

### Proposed Improvement
1. Keep the separation but clarify **where** each piece of validation logic lives:
   - `PipelineOrchestrator`: 
     - high-level "does pipeline exist?" checks, 
     - param validation (matching `ParamDefinition` to actual CLI inputs).  
   - `DAGExecutor`: 
     - cycle detection, 
     - concurrency management, 
     - plugin retrieval.  
2. Or, **consolidate** the final "step validation" in one place (DAGExecutor) to avoid duplication. The orchestrator can do a simpler "load pipeline → confirm param presence → pass to DAGExecutor" flow.

**Benefits**  
- A single "source of truth" for pipeline step validation.  
- Reduces confusion for developers: "Is the pipeline validated in orchestrator or in DAG executor?"  

**References**  
- **Code**: [`orchestrator.py`](../blob/main/avct/core/orchestrator.py) lines ~90+ vs [`dag_executor.py`](../blob/main/avct/core/dag_executor.py) lines ~220+ (cycle detection and readiness checks).  
- **Docs**: The high-level "Execution Flow" in [`docs/development.md`](../blob/main/docs/development.md#execution-flow).

---

## 6. Revisit Step Parallelism Limits (Add Configurable Workers)

### Observed Issue
- In [`dag_executor.py`](../blob/main/avct/core/dag_executor.py), concurrency is controlled by `self._semaphore = asyncio.Semaphore(self.max_workers)`, where `max_workers` defaults to CPU count or 4.  
- For advanced pipelines, we might want more granular or pipeline-specific concurrency controls.

### Proposed Improvement
1. **Expose** concurrency config in pipeline YAML, for example:
   ```yaml
   concurrency:
     max_workers: 2
   ```  
2. Let the orchestrator apply that concurrency limit in the DAGExecutor.  
3. Possibly add per-step concurrency overrides if certain steps are more resource-intensive.

**Benefits**  
- Fine-grained concurrency is especially helpful for bigger workloads (e.g., running many large summarizations in parallel might overload CPU).  
- Aligns with the concurrency mention in [`docs/development.md`](../blob/main/docs/development.md#parallel-execution --dag-details).

**References**  
- **Code**: [`dag_executor.py`](../blob/main/avct/core/dag_executor.py) around the constructor for `DAGExecutor`.  
- **Docs**: "Parallel Execution & DAG Details" in [`docs/development.md`](../blob/main/docs/development.md#parallel-execution --dag-details).

---

## 7. Reduce Repeated "Mock Mode" Logic

### Observed Issue
- Several plugins (e.g., `VideoDownloadPlugin`, `AudioExtractPlugin`, `AudioTranscribePlugin`) each implement "if mock_mode ... else real_download_or_transcribe".  
- This pattern repeats a lot of code that checks `config.get("mock_mode", False)` and does a mock function.

### Proposed Improvement
- Create a **helper** method or utility class that handles "mock vs. real" logic for you.  
- For instance:
  ```python
  def maybe_mock(mock_mode: bool, real_function, mock_function, *args, **kwargs):
      return mock_function(*args, **kwargs) if mock_mode else real_function(*args, **kwargs)
  ```
- Then each plugin becomes:
  ```python
  result = maybe_mock(
      self.cfg.mock_mode,
      download_youtube_video,
      create_mock_video,
      download_config
  )
  ```
**Benefits**  
- Avoids repeating the if/else branching in every plugin's `run()`.  
- Consistent naming and structure of mock code across the codebase.

**References**  
- **Code**: e.g., [`avct/plugins/source/video_download.py`](../blob/main/avct/plugins/source/video_download.py) lines ~143+ and similar in [`audio_extract.py`](../blob/main/avct/plugins/transform/audio_extract.py).  
- **Docs**: "Functional Plugin Architecture" in [`docs/development.md`](../blob/main/docs/development.md#functional-plugin-architecture).

---

## 8. Clarify Testing Conventions (Flatten "Mock Plugins")

### Observed Issue
- The tests directory has many "mock plugin" classes scattered throughout test files (`MockVideoDownloadPlugin`, `MockAudioExtractPlugin`, etc.).  
- Each "mock plugin" is often repeated in multiple test files for different pipelines. This can lead to drift if we make changes in one place but forget others.

### Proposed Improvement
- Create a **common** `avct/tests/mocks/plugins.py` (or similar) that collects all "mock" plugin classes in one place.  
- Test files can import these mocks as needed.  
- Possibly standardize a naming convention: `class MockPluginName(PluginBase)`.

**Benefits**  
- Central place to maintain mock behaviors.  
- No duplication in each test file.  
- New developers know exactly where to find or add test mocks.

**References**  
- **Code**: [`avct/tests/test_transcribe_pipeline.py`](../blob/main/avct/tests/test_transcribe_pipeline.py) vs [`avct/tests/test_full_pipeline.py`](../blob/main/avct/tests/test_full_pipeline.py).  
- **Docs**: "Testing Strategy" in [`docs/development.md`](../blob/main/docs/development.md#testing-strategy).

---

## 9. Convert Heavily Nested Conditionals into Small Functions

### Observed Issue
- Some large plugin methods or DAG logic blocks have multiple nested `if/else` statements. For instance, in `chapter_detect.py` we see quite a bit of logic for chunking, analyzing timestamps, merging chapters, etc.

### Proposed Improvement
- **Extract** sub-logic into small, named functions. Instead of big code blocks in `run()`, break them down:
  ```python
  async def run(self, context: AVCTContext) -> None:
      ...
      if self.mock_mode:
          result = create_mock_chapters(config)
      else:
          result = await self._detect_chapters_in_transcript(context, config)

      # Then update context as normal
  ```
  - `_detect_chapters_in_transcript`, `_merge_chapter_timestamps`, `_extract_chapter_text`, etc.

**Benefits**  
- Easier to read, debug, and test.  
- Each sub-function can be unit-tested.

**References**  
- **Code**: [`avct/plugins/transform/chapter_detect.py`](../blob/main/avct/plugins/transform/chapter_detect.py) lines ~270+ (the "detect_chapters" logic).  
- **Docs**: "Functional Plugin Architecture" in [`docs/development.md`](../blob/main/docs/development.md#functional-plugin-architecture).

---

## 10. Provide Enhanced CLI Feedback (Better Errors and Summaries)

### Observed Issue
- The CLI prints helpful progress updates, but error messages can sometimes be minimal ("Pipeline failed: <error>").  
- We do have step-level status. However, we might want more detail on **which parameters** were missing or a one-line summary of the pipeline DAG before execution.

### Proposed Improvement
1. **Expand** `run_pipeline` CLI logic to show a short DAG summary before running:
   - For example:  
     ```
     Steps to Execute (youtube_basic):
       1) download
       2) transcribe
       3) summarize (depends on transcribe)
     ```
2. **Improve** error messages by adding a short "Run `avct show <pipeline_id>` for details" or referencing the docs.  
3. Potentially store a more verbose error message in `task_history.json` for debugging.

**Benefits**  
- **Developer-friendly**: quick checks for pipeline shape before it runs.  
- More robust error debugging.  
- Confirms best practice from "User Experience" standpoint as described in [`docs/cli-flow-details.md`](../blob/main/docs/cli-flow-details.md).

---

# Summary of Benefits

These recommended changes:
1. **Simplify** the code by removing duplication (`fail_on_error` vs `critical`, repeated "mock_mode" if statements).  
2. **Clarify** the plugin architecture with uniform config usage.  
3. **Improve** maintainability (single location for mock plugins, smaller sub-functions).  
4. **Enhance** developer onboarding: consistent patterns and error messaging.  
5. **Extend** concurrency to be more configurable, matching large-scale pipeline needs.

Each suggestion aligns with the principles in [`docs/development.md`](../blob/main/docs/development.md#functional-plugin-architecture) — especially the push for a "functional core" (pure functions for chunking, summarizing, etc.) plus simple, consistent "imperative shell" (plugins that orchestrate them). By focusing on these areas, you'll see a **clearer** codebase with **easier** debugging, **less** duplication, and **stronger** developer experience.

---

## Citations & References

1. **`docs/development.md`** – [Functional Plugin Architecture](../blob/main/docs/development.md#functional-plugin-architecture), [Plugin Development Guidelines](../blob/main/docs/development.md#plugin-development-guidelines)  
2. **`avct/core/step_config.py`** – [Handles both `critical` and `fail_on_error`](../blob/main/avct/core/step_config.py)  
3. **`avct/plugins/plugin_base.py`** – [Abstract plugin structure with `requirements`](../blob/main/avct/plugins/plugin_base.py)  
4. **`avct/core/plugin_discovery.py`** – [Automatic plugin discovery logic](../blob/main/avct/core/plugin_discovery.py)  
5. **`avct/plugins/__init__.py`** – [Manual registration of plugins vs. dynamic discovery](../blob/main/avct/plugins/__init__.py)  
6. **`avct/core/dag_executor.py`** – [Semaphore-based concurrency, cycle detection, step running](../blob/main/avct/core/dag_executor.py)  
7. **`docs/cli-flow-details.md`** – [User experience for CLI output, progress, errors](../blob/main/docs/cli-flow-details.md)

---

*These improvements will move the codebase closer to the **functional, modular** style described in your documents, make it more approachable for new developers, and simplify future expansions or integrations.*

---

## Progress Update: 2024-01-24

### Completed Changes:
1. Removed hardcoded plugin registrations from `avct/plugins/__init__.py`
   - Deleted all manual imports of plugin classes
   - Removed `register_plugins` function
   - Added docstring explaining dynamic discovery

### Additional Improvements:
1. Verified that `StepRegistry` already handles plugin discovery correctly via `discover_and_register()`
2. Confirmed no other references to old `register_plugins` function exist in codebase
3. System now relies entirely on dynamic plugin discovery

### Learnings and Notes:
1. The plugin discovery system was already well-implemented in `StepRegistry`
2. The transition to fully dynamic discovery was clean as the infrastructure was in place
3. No changes were needed to `dependency_container.py` as it was already using the proper discovery mechanism

# Task: Improve Plugin Organization, Parameter Definitions, and Step Behavior

## Overview
