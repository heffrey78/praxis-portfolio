# Implementation Plan: TASK-20250702-01 - Agent Pipeline Automated Testing

**Start Date**: TBD  
**Target Completion**: TBD + 10 days  
**Developer**: TBD

## Overview

This implementation plan breaks down the agent pipeline automated testing feature into concrete, actionable steps with clear dependencies and validation criteria.

## Pre-Implementation Checklist

- [ ] Review all related documentation:
  - [ ] `TASK-REQUIREMENTS-20250702-01-agent-pipeline-testing.md`
  - [ ] `TASK-REQUIREMENTS-20250702-01-agent-pipeline-testing-technical-context.md`
  - [ ] `TASK-REQUIREMENTS-20250702-01-agent-pipeline-testing-task-breakdown.md`
- [ ] Set up development branch: `feature/agent-pipeline-testing`
- [ ] Verify test pipeline works: `pdm run praxis pipeline run data-collection-agent`

## Phase 1: Foundation Components (Days 1-2)

### Day 1: Dialogue Provider Implementation

**Morning (4 hours)**
1. Create `src/cli/dialogue_provider.py`:
   ```python
   class DialogueProvider:
       def __init__(self, responses: Union[str, List[str]])
       def get_next_response(self) -> str
       def has_responses(self) -> bool
       def reset(self) -> None
   ```

2. Implement file parsing logic:
   - Read file line by line
   - Strip whitespace
   - Skip empty lines and comments (#)
   - Handle encoding issues

3. Implement inline array support:
   - Parse JSON arrays
   - Convert to response queue

**Afternoon (4 hours)**
4. Create comprehensive unit tests:
   - Test file parsing
   - Test inline arrays
   - Test FIFO behavior
   - Test exhaustion handling
   - Test edge cases (empty file, malformed data)

5. Add logging and error handling:
   - Log response consumption
   - Clear error messages
   - Graceful degradation

**Validation**: All DialogueProvider tests pass

### Day 2: Agent Model Extension

**Morning (4 hours)**
1. Modify `src/plugins/core/agent/models.py`:
   ```python
   class AgentInput(BaseModel):
       # Existing fields...
       dialogue: Optional[Union[str, List[str]]] = None
       prompt: Optional[str] = None
       dialogue_mode: Optional[Literal["direct", "llm"]] = "direct"
   ```

2. Update model validation:
   - Validate dialogue format
   - Handle file vs inline detection
   - Validate mode selection

3. Create parameter parsing utilities:
   - Extract dialogue from context
   - Handle @ prefix for files
   - Parse inline JSON arrays

**Afternoon (4 hours)**
4. Update agent plugin tests:
   - Test new fields
   - Test parameter flow
   - Test validation rules

5. Document parameter usage:
   - Update plugin docstrings
   - Add usage examples

**Validation**: Agent model tests pass, parameters flow correctly

## Phase 2: LLM Plugin Development (Days 3-5)

### Day 3: LLM Plugin Structure

**Morning (4 hours)**
1. Create plugin package structure:
   ```
   src/plugins/core/llm/
   ├── __init__.py
   ├── plugin.py
   ├── models.py
   ├── types.py
   └── utils.py
   ```

2. Define models in `models.py`:
   ```python
   class LLMInput(BaseModel):
       messages: List[Dict[str, str]]
       system_prompt: Optional[str] = None
       temperature: float = 0.7
       model: Optional[str] = None
       
   class LLMOutput(BaseModel):
       response: str
       model_used: str
       tokens_used: Optional[int] = None
   ```

3. Create type definitions in `types.py`

**Afternoon (4 hours)**
4. Implement basic plugin skeleton:
   - Inherit from PluginBase
   - Set up configuration
   - Add placeholder methods

5. Set up plugin tests structure:
   - Unit test files
   - Mock fixtures
   - Test utilities

**Validation**: Plugin discovered by system, basic tests pass

### Day 4: LLM Chat Implementation

**Morning (4 hours)**
1. Implement chat method following content_summarize pattern:
   ```python
   async def chat(self, context, messages, temperature, response_format, model_name=None):
       # Provider selection
       # Message formatting
       # API call
       # Response parsing
   ```

2. Add provider integration:
   - Use ServiceRegistry
   - Handle provider selection
   - Implement fallbacks

**Afternoon (4 hours)**
3. Add error handling:
   - Rate limit handling
   - Retry logic
   - Timeout management
   - Provider errors

4. Implement response formatting:
   - Parse API responses
   - Extract content
   - Handle different formats

**Validation**: LLM plugin can make successful API calls

### Day 5: LLM Plugin Polish

**Morning (4 hours)**
1. Add configuration options:
   - Model selection
   - Temperature control
   - Max tokens
   - Response format

2. Implement system prompt support:
   - Merge with user messages
   - Support personas
   - Template variables

**Afternoon (4 hours)**
3. Comprehensive plugin testing:
   - Mock API responses
   - Test error scenarios
   - Test configuration
   - Performance tests

4. Plugin documentation:
   - Usage examples
   - Configuration guide
   - Best practices

**Validation**: All LLM plugin tests pass, documentation complete

## Phase 3: Integration (Days 6-8)

### Day 6: Interactive Executor Integration

**Morning (4 hours)**
1. Modify `src/cli/interactive_pipeline_executor.py`:
   - Detect dialogue parameter
   - Create DialogueProvider instance
   - Store in execution context

2. Modify `_handle_unified_executor_suspension`:
   - Check for dialogue provider
   - Override input collection
   - Maintain manual fallback

**Afternoon (4 hours)**
3. Implement response injection:
   - Replace input() calls
   - Display responses as typed
   - Handle multi-line responses

4. Add mode detection:
   - Check for LLM mode
   - Initialize LLM plugin if needed
   - Configure response generation

**Validation**: Basic dialogue injection works

### Day 7: LLM Mode Integration

**Morning (4 hours)**
1. Implement LLM response generation:
   - Extract agent question
   - Build LLM prompt
   - Generate contextual response
   - Return to agent

2. Add conversation context:
   - Track conversation history
   - Include in LLM prompts
   - Maintain context window

**Afternoon (4 hours)**
3. Handle mode switching:
   - Direct vs LLM logic
   - Parameter validation
   - Error handling

4. Integration testing:
   - Test both modes
   - Test mode switching
   - Test error scenarios

**Validation**: Both direct and LLM modes work

### Day 8: Parameter Enhancement & Edge Cases

**Morning (4 hours)**
1. Review parameter handling:
   - Check @ syntax support
   - Verify inline arrays work
   - Test parameter precedence

2. Handle edge cases:
   - Empty dialogue files
   - Malformed responses
   - Mode conflicts
   - Missing dependencies

**Afternoon (4 hours)**
3. Performance optimization:
   - Response caching
   - Efficient file reading
   - Memory management

4. Error message improvement:
   - Clear user feedback
   - Actionable errors
   - Debug information

**Validation**: All edge cases handled gracefully

## Phase 4: Testing & Documentation (Days 9-10)

### Day 9: Comprehensive Testing

**Morning (4 hours)**
1. Create integration test suite:
   - `tests/integration/test_agent_dialogue.py`
   - Test real pipelines
   - Test various scenarios
   - Test error conditions

2. Create test fixtures:
   - Sample dialogue files
   - Test pipelines
   - Mock responses

**Afternoon (4 hours)**
3. End-to-end testing:
   - data-collection-agent
   - Custom test pipelines
   - Error scenarios
   - Performance tests

4. Fix any discovered issues:
   - Bug fixes
   - Performance improvements
   - Edge case handling

**Validation**: All tests green, no regressions

### Day 10: Documentation & Release

**Morning (4 hours)**
1. Create user guide:
   - `docs/guides/testing-agent-pipelines.md`
   - Getting started
   - Usage examples
   - Best practices
   - Troubleshooting

2. Create example files:
   - Sample dialogue files
   - Sample prompts
   - Test pipelines

**Afternoon (4 hours)**
3. Update existing documentation:
   - CLI help text
   - Plugin documentation
   - API documentation

4. Final validation:
   - Run all tests
   - Manual testing
   - Documentation review
   - Code review preparation

**Validation**: Feature complete and documented

## Post-Implementation

### Code Review Checklist
- [ ] All tests passing
- [ ] No linting errors
- [ ] Type checking passes
- [ ] Documentation complete
- [ ] Examples working
- [ ] Performance acceptable

### Release Notes
```markdown
### New Features
- Automated testing for agent-based pipelines
- DialogueProvider for scripted responses
- Generic LLM plugin for response generation
- Support for both direct and LLM response modes

### Usage
- Direct mode: `-p "dialogue=@responses.txt"`
- LLM mode: `-p "dialogue=@context.txt" -p "dialogue_mode=llm"`
- Inline responses: `-p 'dialogue=["response1", "response2"]'`
```

### Future Enhancements
1. Response timing simulation
2. Conditional responses based on agent state
3. Response templates with variables
4. Multi-agent conversation support
5. Response recording for test generation

## Risk Mitigation

### High Risk Areas
1. **Interactive Executor Modification**
   - Mitigation: Extensive testing, feature flag if needed
   - Rollback plan: Revert executor changes

2. **LLM Provider Integration**
   - Mitigation: Timeout handling, fallback options
   - Rollback plan: Disable LLM mode

3. **Backwards Compatibility**
   - Mitigation: No changes when dialogue not provided
   - Rollback plan: Version flag for old behavior

### Testing Strategy
- Unit tests for each component
- Integration tests for workflows
- Manual testing of edge cases
- Performance benchmarking
- User acceptance testing

## Success Metrics

1. **Functionality**
   - All acceptance criteria met
   - No regression in existing features
   - Performance within 10% of manual mode

2. **Quality**
   - >90% test coverage for new code
   - No critical bugs in first week
   - Documentation rated helpful

3. **Adoption**
   - Used in CI/CD pipelines
   - Positive developer feedback
   - Reduction in manual testing time