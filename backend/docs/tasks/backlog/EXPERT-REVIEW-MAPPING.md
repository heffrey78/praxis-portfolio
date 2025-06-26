# Expert Review Findings → Task Mapping

This document maps all findings from the expert code review to our created tasks, identifying any gaps that need to be addressed.

## Review Finding Coverage Analysis

### 1. CI/Build Status Issues

**Finding**: "pytest currently fails at collection (11 import errors: questionary, anthropic, slack_sdk, RestrictedPython)"

**Coverage**: ❌ **NOT COVERED** - Need new task
- This blocks all other work as tests can't run
- Requires optional dependency guards or test environment fixes

**Action**: Create **TASK-20250623-09-fix-test-dependencies.md**

### 2. CheckpointManager Issues

#### 2a. Checkpoint Atomicity
**Finding**: "_save_json_with_lock writes directly to target file. If process crashes mid-write, checkpoint can be truncated."

**Coverage**: ❌ **NOT COVERED** - Critical infrastructure issue
- Needs atomic file operations (write to tmp + rename)

**Action**: Create **TASK-20250623-10-checkpoint-atomicity.md**

#### 2b. Async-in-Sync Issue  
**Finding**: "All _save_* helpers are async but call synchronous Path.write_text/write_bytes → blocks event loop"

**Coverage**: ❌ **NOT COVERED** - Performance issue
- Needs aiofiles or threadpool execution

**Action**: Add to **TASK-20250623-10-checkpoint-atomicity.md**

#### 2c. Cross-Process Resume Lock
**Finding**: "CheckpointManager.start_resume uses in-process threading.Lock. Cross-process protection missing"

**Coverage**: ❌ **NOT COVERED** - Concurrency bug
- Needs file-based locking mechanism

**Action**: Create **TASK-20250623-11-cross-process-locking.md**

#### 2d. Large Object Handling
**Finding**: "Objects >1MB pickle-dumped without compression; no checksum/corruption check"

**Coverage**: ❌ **NOT COVERED** - Data integrity issue
- Needs compression and integrity checking

**Action**: Add to **TASK-20250623-10-checkpoint-atomicity.md**

#### 2e. Pickle Security
**Finding**: "Pickle deserialisation not sandboxed → RCE risk if artifact dir tampered"

**Coverage**: ❌ **NOT COVERED** - Security vulnerability
- Needs secure deserialization or JSON-only approach

**Action**: Create **TASK-20250623-12-secure-deserialization.md**

### 3. DAGExecutor Issues

#### 3a. Context Mutation Race Condition
**Finding**: "DAGExecutor mutates single PipelineContext from parallel awaited steps without locks"

**Coverage**: ❌ **NOT COVERED** - Concurrency bug
- Needs asyncio.Lock or per-step namespacing

**Action**: Create **TASK-20250623-13-context-thread-safety.md**

### 4. Code Quality Issues

#### 4a. Private Context Access
**Finding**: "Widespread direct access to private context._data"

**Coverage**: ✅ **PARTIALLY COVERED** in TASK-20250623-02
- Only covers artifact manager access, not general _data access
- Needs expansion to cover all private attribute access

**Action**: Expand **TASK-20250623-02** to include all private access patterns

#### 4b. Enum Duplication
**Finding**: "StepStatus enum duplicated in executor vs elsewhere"

**Coverage**: ❌ **NOT COVERED** - Code organization issue

**Action**: Add to **TASK-20250623-03** (type annotations task)

### 5. Documentation Gaps

**Finding**: "Code-level docstrings sparse in new modules (CheckpointManager, SuspendContext)"

**Coverage**: ✅ **COVERED** in TASK-20250623-08
- User documentation task should include API docs

### 6. Testing Gaps

**Finding**: "Coverage for concurrent resume, atomic-write failure paths, JSON-schema validation missing"

**Coverage**: ✅ **PARTIALLY COVERED** in TASK-20250623-06
- Integration tests task covers concurrent resume
- Need to add atomic-write and schema validation tests

**Action**: Update **TASK-20250623-06** to explicitly include these test scenarios

### 7. Backlog Tasks Status

All five backlog tasks (01-05) were noted as "NOT STARTED":

1. **Minimal Agent Plugin** → ✅ We implemented this (though with issues)
2. **CLI Resume Command** → ✅ **COVERED** in TASK-20250623-05
3. **Data Extraction Plugin** → ❌ **NOT COVERED** - Still needed
4. **Example PII Pipeline** → ❌ **NOT COVERED** - Still needed  
5. **API Suspend/Resume Endpoints** → ❌ **NOT COVERED** - Still needed

## Summary of Gaps Requiring New Tasks

### Critical Infrastructure Issues (Must Fix First)
1. **TASK-20250623-09**: Fix Test Dependencies
   - Add optional dependency guards
   - Make pytest collection work
   - BLOCKS ALL OTHER WORK

2. **TASK-20250623-10**: Fix Checkpoint Atomicity & I/O
   - Atomic file writes (tmp + rename)
   - Async I/O (aiofiles or threadpool)
   - Large object compression
   - Corruption detection (checksums)

3. **TASK-20250623-11**: Implement Cross-Process Locking
   - File-based locking for checkpoints
   - Prevent concurrent resume across processes

4. **TASK-20250623-12**: Secure Deserialization
   - Replace pickle with secure alternative
   - Or implement sandboxed pickle loading
   - Add signature verification

5. **TASK-20250623-13**: Fix Context Thread Safety
   - Add locks for parallel step mutations
   - Or implement per-step namespacing
   - Prevent race conditions

### Feature Completion Tasks
6. **TASK-20250623-14**: Implement Data Extraction Plugin
   - From original backlog TASK-20250122-03

7. **TASK-20250623-15**: Create Example PII Pipeline
   - From original backlog TASK-20250122-04

8. **TASK-20250623-16**: Add API Suspend/Resume Endpoints
   - From original backlog TASK-20250122-05

## Updates Needed to Existing Tasks

### TASK-20250623-02 (Remove Direct Access)
**Add**: Coverage of all private attribute access, not just artifact_manager
- context._data access patterns
- Provide official getter/setter API

### TASK-20250623-03 (Type Annotations)  
**Add**: Fix enum duplication issue
- Centralize StepStatus enum
- Remove duplicates

### TASK-20250623-06 (Integration Tests)
**Add**: Specific test scenarios for:
- Atomic write failure paths
- JSON schema validation
- Cross-process resume attempts
- Checkpoint corruption recovery

## Recommended Priority Order

### Phase 1: Unblock Development
1. **TASK-09**: Fix test dependencies (BLOCKER)

### Phase 2: Critical Fixes
2. **TASK-10**: Checkpoint atomicity
3. **TASK-11**: Cross-process locking  
4. **TASK-12**: Secure deserialization
5. **TASK-13**: Context thread safety
6. **TASK-01**: Agent async/sync (already created)
7. **TASK-02**: Remove direct access (already created)

### Phase 3: Feature Completion
8. **TASK-05**: CLI resume command (already created)
9. **TASK-14**: Data extraction plugin
10. **TASK-15**: PII pipeline example
11. **TASK-16**: API endpoints

### Phase 4: Quality & Documentation
12. **TASK-03**: Type annotations (already created)
13. **TASK-04**: Error handling (already created)
14. **TASK-06**: Integration tests (already created)
15. **TASK-07**: Test infrastructure (already created)
16. **TASK-08**: User documentation (already created)

## Validation Against Expert Review

✅ All "Critical (blocker)" items covered:
- Test suite issues → TASK-09
- Atomic file writes → TASK-10

✅ All "Major" items covered:
- Cross-process lock → TASK-11
- Pickle security → TASK-12  
- Context synchronization → TASK-13

✅ All "Minor" items covered:
- Type-safe context API → TASK-02 (expanded)
- Enum centralization → TASK-03 (expanded)
- Async I/O → TASK-10

✅ All backlog items addressed:
- Agent plugin → Done (with issues to fix)
- CLI resume → TASK-05
- Data extraction → TASK-14 (new)
- PII example → TASK-15 (new)
- API endpoints → TASK-16 (new)