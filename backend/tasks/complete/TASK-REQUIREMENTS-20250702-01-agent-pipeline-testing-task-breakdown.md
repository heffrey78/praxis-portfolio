# Task Breakdown: Agent Pipeline Automated Testing

## Phase 1: Foundation - Dialogue Support Infrastructure

### Task 1.1: Create Dialogue Provider
- **Description**: Build core dialogue response management system
- **Files involved**: 
  - Create: `src/cli/dialogue_provider.py`
  - Create: `tests/cli/test_dialogue_provider.py`
- **Pattern reference**: Input handling in `src/cli/pipeline_event_handler.py`
- **Dependencies**: None
- **Estimated effort**: 1 day

Key implementation:
- DialogueProvider class with FIFO queue
- Support for file parsing (one response per line)
- Support for inline arrays
- Error handling when responses exhausted

### Task 1.2: Extend Agent Input Model
- **Description**: Add dialogue parameters to agent plugin
- **Files involved**:
  - Modify: `src/plugins/core/agent/models.py`
  - Create: Tests for new fields
- **Pattern reference**: Pydantic models in `src/plugins/transform/content_summarize/models.py`
- **Dependencies**: None
- **Estimated effort**: 0.5 days

Fields to add:
```python
dialogue: Optional[Union[str, List[str]]] = None
prompt: Optional[str] = None
dialogue_mode: Optional[Literal["direct", "llm"]] = "direct"
```

## Phase 2: Core Implementation - LLM Plugin

### Task 2.1: Create LLM Plugin Structure
- **Description**: Set up new plugin package with proper structure
- **Files involved**:
  - Create: `src/plugins/core/llm/__init__.py`
  - Create: `src/plugins/core/llm/plugin.py`
  - Create: `src/plugins/core/llm/models.py`
  - Create: `src/plugins/core/llm/types.py`
- **Pattern reference**: `src/plugins/transform/content_summarize/`
- **Dependencies**: Task 1.2
- **Estimated effort**: 1 day

### Task 2.2: Implement LLM Chat Functionality
- **Description**: Build chat method following established patterns
- **Files involved**:
  - Implement: `src/plugins/core/llm/plugin.py`
  - Create: `src/plugins/core/llm/utils.py` (if needed)
- **Pattern reference**: Chat method in `src/plugins/transform/content_summarize/utils.py`
- **Dependencies**: Task 2.1
- **Estimated effort**: 1-2 days

Features:
- System prompt support
- Model selection
- Temperature control
- Response format handling
- Error handling and retries

## Phase 3: Integration - Connect Components

### Task 3.1: Integrate Dialogue Provider with Agent
- **Description**: Modify interactive executor to use dialogue responses
- **Files involved**:
  - Modify: `src/cli/interactive_pipeline_executor.py`
  - Modify: `src/cli/pipeline_event_handler.py` (optional)
- **Pattern reference**: Suspension handling in `_handle_unified_executor_suspension()`
- **Dependencies**: Tasks 1.1, 1.2
- **Estimated effort**: 1-2 days

Implementation points:
- Detect dialogue parameter in context
- Create DialogueProvider instance
- Override input collection
- Maintain compatibility with manual mode

### Task 3.2: Implement LLM Mode Integration
- **Description**: Connect LLM plugin for dynamic responses
- **Files involved**:
  - Modify: `src/cli/interactive_pipeline_executor.py`
  - Create: Integration tests
- **Pattern reference**: Plugin invocation patterns
- **Dependencies**: Tasks 2.2, 3.1
- **Estimated effort**: 1 day

### Task 3.3: Parameter Handling Enhancement
- **Description**: Add file parameter support to pipeline CLI
- **Files involved**:
  - Review: `src/cli/commands/pipeline.py`
  - Possibly modify parameter parsing
- **Pattern reference**: Plugin run command's `@` handling
- **Dependencies**: None
- **Estimated effort**: 0.5 days

## Phase 4: Testing and Validation

### Task 4.1: Unit Test Suite
- **Description**: Comprehensive unit tests for all components
- **Files involved**:
  - Create: `tests/cli/test_dialogue_provider.py`
  - Create: `tests/plugins/core/test_llm_plugin.py`
  - Update: Agent plugin tests
- **Pattern reference**: Existing test patterns
- **Dependencies**: All implementation tasks
- **Estimated effort**: 1 day

### Task 4.2: Integration Tests
- **Description**: End-to-end pipeline tests with dialogue
- **Files involved**:
  - Create: `tests/integration/test_agent_dialogue.py`
  - Test fixtures and dialogue files
- **Pattern reference**: `tests/integration/test_agent_plugin.py`
- **Dependencies**: Task 4.1
- **Estimated effort**: 1 day

Test scenarios:
- Basic dialogue file
- LLM mode with personas
- Error cases
- Mixed mode operation

### Task 4.3: Documentation
- **Description**: User guide and examples
- **Files involved**:
  - Create: `docs/guides/testing-agent-pipelines.md`
  - Update: Plugin documentation
  - Create: Example dialogue files
- **Pattern reference**: Existing guides
- **Dependencies**: All tasks
- **Estimated effort**: 0.5 days

## Summary

**Total Estimated Effort**: 8-10 days

**Critical Path**:
1. Dialogue Provider (1.1) → Agent Integration (3.1)
2. LLM Plugin (2.1, 2.2) → LLM Mode Integration (3.2)

**Parallelizable Tasks**:
- Phase 1 and Phase 2 can be developed in parallel
- Task 3.3 (parameter handling) can be done anytime

**High-Risk Tasks**:
- Task 3.1: Integration with interactive executor (most complex)
- Task 2.2: LLM provider integration (external dependencies)