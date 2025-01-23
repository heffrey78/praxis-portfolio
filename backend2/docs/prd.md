Below is a Product Requirements Document (PRD) for refactoring the existing AudioVideo Compression Toolkit (AVCT) codebase into a more flexible, parallelizable, DAG-driven pipeline architecture. This PRD is broken down into **incremental, testable steps** so a developer can follow it methodically.

---

# Product Requirements Document (PRD)

## 1. Overview

The AudioVideo Compression Toolkit (AVCT) currently processes audio-video inputs (e.g., from YouTube links) in a mostly linear series of steps (download, extract, transcribe, etc.). However, the existing architecture is tightly coupled, making it difficult to:

1. Parallelize tasks that can run simultaneously (e.g., generating summary, overview, chapters, Q&A).
2. Extend with new content types (e.g., PDFs, blog posts, multiple videos).
3. Use a more declarative “pipeline definition” approach rather than hard-coded sequences.

**Goal**: Implement a pipeline orchestrator that supports **mandatory sequences** (like “download → extract → transcribe”) and **branching parallel tasks** (like summary, overview, QA, etc.). This system should be **configurable** via a pipeline definition (YAML or JSON), so adding new steps or new file types is straightforward.

---

## 2. Objectives & Success Criteria

1. **DAG-Based Pipeline**:
   - Each step declares its dependencies, allowing the orchestrator to run steps in parallel when dependencies are satisfied.

2. **Plugin-Style Processors**:
   - Each processing step (e.g., “TranscribeAudio,” “GenerateChapters”) is encapsulated in a small plugin with a consistent interface.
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
2. **Build DAG**: The orchestrator constructs a directed acyclic graph of steps (e.g., “download_video → extract_audio → transcribe_audio → {summary, overview, chapters, QA} → finalize”).
3. **Schedule Execution**:
   - Each step is a plugin that has `run(context)` and states its `depends_on`.
   - Once a step’s dependencies are done, that step is free to run (in parallel if concurrency is available).
4. **Update Shared Context**:
   - Steps read and write from a shared `AVCTContext` or dictionary (files, transcripts, intermediate artifacts).
5. **Final Step** (optional aggregator) merges results or signals completion.

### 4.2. UML System Architecture Diagram (Mermaid)

```mermaid
---
title: Next-Gen AVCT Pipeline Architecture
---
classDiagram
    direction TB

    class PipelineOrchestrator {
        +runPipeline(context: AVCTContext, pipelineId: str): void
        -loadPipelineConfig(yamlPath: str): PipelineDefinition
        -resolveDependencies(definition: PipelineDefinition)
        -scheduleStepsInDAG(definition: PipelineDefinition)
    }

    class PipelineDefinition {
        +id: str
        +steps: List~StepConfig~
    }

    class StepConfig {
        +name: str
        +plugin: str
        +depends_on: List~str~
    }

    class PluginBase {
        +run(context: AVCTContext): void
        +requirements: List~str~
        +outputs: List~str~
    }

    class AVCTContext {
        .. Shared data: <br> file paths, transcripts, results ..
    }

    class DAGExecutor {
        +executeDAG(steps: List~StepConfig~, registry: StepRegistry, context: AVCTContext): void
    }

    class StepRegistry {
        +getPlugin(pluginName: str): PluginBase
    }

    class VideoDownloaderPlugin {
        +run(context: AVCTContext): void
    }

    class AudioExtractorPlugin {
        +run(context: AVCTContext): void
    }

    class TranscribePlugin {
        +run(context: AVCTContext): void
    }

    class SummarizerPlugin {
        +run(context: AVCTContext): void
    }

    class QAPlugin {
        +run(context: AVCTContext): void
    }

    class OpenAIClient {
        +api_key: str
        +chat(messages: List~dict~): dict
    }

    PipelineOrchestrator --> PipelineDefinition : "reads pipeline config"
    PipelineDefinition --> StepConfig : "1..* steps"
    PipelineOrchestrator --> StepRegistry : "to find plugin classes"
    PipelineOrchestrator --> DAGExecutor : "delegates DAG execution"
    DAGExecutor --> StepConfig : "executes in dependency order"
    DAGExecutor --> PluginBase : "calls run(context)"
    StepRegistry --> PluginBase : "returns plugin instance"
    PluginBase <|-- VideoDownloaderPlugin
    PluginBase <|-- AudioExtractorPlugin
    PluginBase <|-- TranscribePlugin
    PluginBase <|-- SummarizerPlugin
    PluginBase <|-- QAPlugin
    SummarizerPlugin --> OpenAIClient : "uses for LLM-based summarizing"
    TranscribePlugin --> OpenAIClient : "uses for LLM-based transcription"
    PluginBase ..> AVCTContext : "reads/writes data"
```

---

## 5. Incremental Implementation Plan

This plan is broken down into **steps** that can be tackled one by one. Each step **must** have associated tests to ensure we do not break existing features.

### 5.1. Step 1: Introduce `PluginBase` and “Registry”

1. **Create** a `plugins/` directory.
2. **Define** a `PluginBase` abstract class with:
   - `run(context: dict) -> dict` (or `AVCTContext`),
   - optional `requirements` and `outputs` lists (for clarity).
3. **Create** a `StepRegistry` object or dictionary that maps plugin names to plugin classes.
   - Example:
     ```python
     PLUGINS = {
       "video_downloader": VideoDownloaderPlugin,
       "audio_extractor": AudioExtractorPlugin,
       ...
     }
     ```
4. **Refactor** existing code in one or two small tasks (like `download_audio`, `extract_audio`) to become separate plugin classes.  
5. **Unit Test** each plugin in isolation to confirm the plugin does what the old code did.

**Acceptance Criteria**:
- We can create and run one or two plugin classes from the new `plugins/` folder.  
- Tests pass for these refactored pieces.

---

### 5.2. Step 2: Implement `PipelineDefinition` & Basic Orchestrator (Linear)

1. Create `PipelineDefinition` and `StepConfig` data classes to store step order & plugin references.  
2. Add a `PipelineOrchestrator.runPipeline(context, pipelineId)` that:
   - Loads a pipeline config (e.g., JSON or YAML).
   - Iterates steps in **hard-coded** linear order for now (no DAG yet).
3. Convert your existing “download → extract → transcribe → summarize” flow into a pipeline definition that references the new plugin classes.  

**Acceptance Criteria**:
- A single pipeline (e.g., `youtube_pipeline`) is defined in YAML.
- Orchestrator reads it, runs the plugins in linear order, and produces the same final artifacts as before (transcript, etc.).
- Tests confirm correct operation.

---

### 5.3. Step 3: Introduce DAG Execution for Parallel Steps

1. In the `PipelineDefinition`, allow `depends_on: [some_step, ...]` for each `StepConfig`.  
2. Implement a small `DAGExecutor` that:
   - Builds a directed acyclic graph of steps based on `depends_on`.
   - Finds steps whose dependencies are satisfied, runs them (in a thread pool or async if desired).
   - Continues until all steps finish or fail.  
3. In your pipeline YAML, define a scenario like:
   ```yaml
   steps:
     - name: download_video
       plugin: video_downloader
       depends_on: []
     - name: extract_audio
       plugin: audio_extractor
       depends_on: [download_video]
     - name: transcribe_audio
       plugin: transcribe
       depends_on: [extract_audio]
     - name: generate_summary
       plugin: summarizer
       depends_on: [transcribe_audio]
     - name: generate_chapters
       plugin: chapter_detector
       depends_on: [transcribe_audio]
     - name: finalize
       plugin: aggregator
       depends_on: [generate_summary, generate_chapters]
   ```
4. Ensure that **generate_summary** and **generate_chapters** run in **parallel** after `transcribe_audio` completes, then converge on `finalize`.

**Acceptance Criteria**:
- With concurrency, the summary and chapters are produced in parallel, visible in logs or in test mocks (both tasks start only after transcription).  
- The pipeline finishes with `finalize` after all parallel tasks are done.  

---

### 5.4. Step 4: Migrate Key AVCT Steps into Plugins

1. Move each major existing step into a plugin:
   - **VideoDownloaderPlugin**
   - **AudioExtractorPlugin** 
   - **TranscribePlugin** 
   - **SummarizerPlugin** 
   - **ChaptersPlugin**
   - **QAPlugin** 
   - Possibly **OverviewPlugin**, etc.
2. Remove or reduce old monolithic “process_video.py” code that strings everything together. That logic is now replaced by pipeline definitions + orchestrator.

**Acceptance Criteria**:
- The entire old linear code is replaced by orchestrator + plugins.  
- The code organizes well in `plugins/` with each plugin tested individually.

---

### 5.5. Step 5: Provide Additional Pipeline for PDF or Web Content

1. Demonstrate how easy it is to add a new pipeline type for “arxiv_pdf_pipeline” or “web_article_pipeline.”  
2. If relevant, add a plugin like `PDFTextExtractorPlugin` or `WebScraperPlugin`, hooking them into the orchestrator config.

**Acceptance Criteria**:
- A second pipeline is tested that handles new file types or content.  
- Parallel steps are also shown in the second pipeline config.

---

### 5.6. Step 6: Integration & Load Tests

- Conduct integration tests across the entire pipeline for typical user scenarios (1 YouTube link, multiple YouTube links, an arXiv PDF, etc.).  
- Possibly run concurrency tests (simulate 2 or 3 videos being processed in parallel pipelines).

**Acceptance Criteria**:
- Confirm performance benefits from parallel tasks.  
- Confirm no data collisions in `AVCTContext` for multiple items processed concurrently (if that scenario is required).

---

### 5.7. Step 7: Cleanup and Documentation

1. Remove any leftover “dead code” from the old approach.  
2. Provide developer docs or a short README describing how to:
   - Create a new plugin,
   - Add a pipeline config,
   - Run the orchestrator in local or Docker environment.

**Acceptance Criteria**:
- The codebase is free of old references.  
- The pipeline approach is fully documented.

---

## 6. Testing & Validation Approach

1. **Unit Tests**:
   - Each plugin function/class has isolated tests.  
   - The orchestrator’s DAG logic has tests ensuring correct ordering and detection of cycles or missing dependencies.
2. **Integration Tests**:
   - Full “YouTube pipeline” test that runs from download to final aggregator.  
   - Confirm parallel tasks run post-transcription.  
3. **Performance / Concurrency Tests**:
   - If concurrency is introduced, run tests verifying no race conditions, no corruption of shared data, and speed improvements.

---

## 7. Timeline and Milestones

| Milestone                          | Estimated Duration | Deliverable/Notes                                      |
|-----------------------------------|--------------------|--------------------------------------------------------|
| **Step 1**: Plugin base & registry| 2-3 days           | Demo: Some old code as plugins, tested in isolation.   |
| **Step 2**: Basic Orchestrator    | 2-3 days           | Single pipeline YAML, linear steps proven.             |
| **Step 3**: DAG & Parallel Steps  | 5 days             | Parallel tasks working, tested on real content.        |
| **Step 4**: Migrate Key Steps     | 5-7 days           | Everything is plugin-based, old monolithic code removed|
| **Step 5**: Additional Pipeline   | 3 days             | E.g., PDF pipeline, tested.                            |
| **Step 6**: Integration Tests     | 3-4 days           | Full end-to-end scenario validated.                    |
| **Step 7**: Cleanup & Docs        | 2-3 days           | Final PR, docs, readme, done.                          |

*Adjust as needed based on team velocity and complexity.*

---

## 8. References

1. **Functional Core, Imperative Shell**:  
   - [Gary Bernhardt’s talk](https://www.youtube.com/watch?v=m0u5EbEpSgo).  
2. **Pipeline + DAG Best Practices**:  
   - Fowler, Martin. “Patterns of Enterprise Application Architecture.”  
   - [Apache Airflow docs](https://airflow.apache.org/docs/apache-airflow/stable/) (similar DAG approach conceptually).  
3. **Plugin Architecture**:  
   - [Python entry_points concept](https://packaging.python.org/specifications/entry-points/) for plugin registration.  
4. **Parallel Processing**:  
   - Python’s `asyncio` or `concurrent.futures` for concurrency.

---

## Conclusion

This document outlines the rationale and an actionable, step-by-step plan for refactoring AVCT into a **DAG-based, plugin-driven** pipeline that supports **parallel tasks**, easy **configuration** changes, and improved maintainability. By following these incremental steps—starting with the base plugin framework, adopting a DAG orchestrator, and successively migrating all processing logic—developers can ensure minimal disruption while gradually achieving the new architecture.