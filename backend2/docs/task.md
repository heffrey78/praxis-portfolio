Below is a description of a task that needs to be completed.

---
Below is a high-level **code review** and **refactoring proposal** focusing on **developer ergonomics**, **simplicity**, and **extensibility**. For each recommendation, I have added references to specific files or sections of the codebase (e.g., [`avct/core/dag_executor.py`](../blob/main/avct/core/dag_executor.py)) and documentation (e.g., [`docs/development.md`](../blob/main/docs/development.md)).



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
