# TASK-20250702-01: Agent Pipeline Automated Testing

**Status**: COMPLETE  
**Priority**: HIGH  
**Type**: Feature  
**Component**: CLI, Plugins  
**Estimated Effort**: 8-10 days

## Summary

Enable automated testing of agent-based pipelines by providing pre-scripted dialogue responses from files or inline arrays, eliminating the need for manual input during test execution.

## Problem

Currently, testing agent-based pipelines requires manual interaction - typing responses one at a time for each agent question. This is time-consuming and makes it difficult to iterate quickly, test multiple scenarios consistently, validate edge cases, and ensure reproducible test results.

## Solution

Create a dialogue response system that:
1. Accepts pre-scripted responses via pipeline parameters
2. Supports both direct response mode and LLM-generated contextual responses
3. Integrates seamlessly with existing agent suspension/resume mechanisms
4. Provides a generic LLM plugin for broader use cases

## Technical Design

### Components

1. **DialogueProvider** - Manages FIFO response queue
   - Location: `src/cli/dialogue_provider.py`
   - Handles file parsing and inline arrays
   - Provides responses on demand

2. **Extended Agent Input Model**
   - Add dialogue parameters to `AgentInput`
   - Support for dialogue, prompt, and dialogue_mode fields

3. **Generic LLM Plugin**
   - Location: `src/plugins/core/llm/`
   - Reusable chat functionality
   - System prompt support
   - Model selection and configuration

4. **Modified Interactive Executor**
   - Integrate DialogueProvider into input flow
   - Maintain compatibility with manual mode
   - Handle mode switching (direct/LLM)

### Usage Examples

```bash
# Direct mode with file
pdm run praxis pipeline run data-collection-agent -p "dialogue=@responses.txt"

# Direct mode with inline array
pdm run praxis pipeline run data-collection-agent -p 'dialogue=["John", "john@example.com", "Python"]'

# LLM mode with persona
pdm run praxis pipeline run data-collection-agent -p "dialogue=@context.txt" -p "prompt=@pirate-persona.txt"

# Explicit LLM mode
pdm run praxis pipeline run data-collection-agent -p "dialogue=@context.txt" -p "dialogue_mode=llm"
```

## Implementation Plan

### Phase 1: Foundation (1.5 days)
- [ ] Create DialogueProvider class with FIFO queue
- [ ] Extend Agent input model with dialogue parameters
- [ ] Unit tests for dialogue provider

### Phase 2: LLM Plugin (2-3 days)
- [ ] Create LLM plugin structure
- [ ] Implement chat functionality with provider integration
- [ ] Add system prompt and model configuration support

### Phase 3: Integration (2-3 days)
- [ ] Integrate DialogueProvider with InteractivePipelineExecutor
- [ ] Implement LLM mode switching logic
- [ ] Enhance parameter handling for file syntax

### Phase 4: Testing & Documentation (2 days)
- [ ] Comprehensive unit test suite
- [ ] Integration tests with real pipelines
- [ ] User guide and examples

## Acceptance Criteria

- [ ] Can run agent pipelines with dialogue file (no manual input)
- [ ] Responses consumed in FIFO order
- [ ] Clear error when dialogue exhausted
- [ ] LLM mode generates contextual responses
- [ ] Both file and inline array syntax work
- [ ] Existing interactive mode unaffected
- [ ] All tests pass

## Dependencies

- Understanding of agent plugin architecture
- PluginInputResolver parameter flow
- LLM provider integration patterns

## Related Files

- Requirements: `tasks/backlog/TASK-REQUIREMENTS-20250702-01-agent-pipeline-testing.md`
- Technical Context: `tasks/backlog/TASK-REQUIREMENTS-20250702-01-agent-pipeline-testing-technical-context.md`
- Task Breakdown: `tasks/backlog/TASK-REQUIREMENTS-20250702-01-agent-pipeline-testing-task-breakdown.md`

## Notes

- Priority on maintaining backwards compatibility
- Consider future extensions for more complex testing scenarios
- LLM plugin should be generic enough for other use cases