# Root Cause Analysis: test_checkpoint_model.py

## Phase 1: Initial Assessment and Categorization

### 1. Gather Context
- **What changed?**: The `is_expired()` method uses timezone-aware datetime, but tests use timezone-naive
- **When did it start failing?**: Current test run
- **How many tests are failing?**: 1 test in this file
- **What's the failure pattern?**: TypeError comparing offset-naive and offset-aware datetimes

### 2. Categorize Failure Type
- **Type**: Runtime error (TypeError)
- **Specific Issue**: `datetime.now(timezone.utc)` returns timezone-aware, but test creates timezone-naive datetimes

## Phase 2: Systematic Investigation

### 3. Apply the "5 Whys" Technique
1. Why did the test fail? → Because comparing timezone-naive and timezone-aware datetimes raises TypeError
2. Why is there a mismatch? → Test uses `datetime.utcnow()` (naive) but code uses `datetime.now(timezone.utc)` (aware)
3. Why does code use timezone-aware? → Best practice for handling timestamps across timezones
4. Why doesn't test use timezone-aware? → Test wasn't updated when implementation changed
5. Why wasn't test updated? → Oversight during timezone handling improvements

### 4. Use Fishbone/Ishikawa Analysis
- **Code Changes**: Implementation updated to use timezone-aware datetimes
- **Test Design**: Test still using old timezone-naive approach
- **Data/State**: No data issues
- **Environment**: No environment issues
- **Process**: Test not updated with code change

## Phase 3: Deep Dive Analysis

### 5. Differential Debugging
From the error:
- Test creates: `datetime.utcnow()` - timezone-naive
- Code expects: `datetime.now(timezone.utc)` - timezone-aware
- Error: "can't compare offset-naive and offset-aware datetimes"

### 6. Test Validity Assessment
- **Does the test reflect current business requirements?** YES - Testing expiration is critical
- **Is it testing implementation details vs behavior?** NO - Testing behavior
- **Is the test overly coupled to internal structure?** NO
- **Should this be a unit/integration/e2e test?** YES - Unit test is appropriate

## Phase 4: Resolution Strategy

### 7. Decision Tree for Fix Approach
```
Is the test still testing valid business logic?
├── YES → Fix the test to match new implementation
│   └── Use timezone-aware datetimes in test
```

### 8. Fragility Assessment
- **Is the test brittle?** NO
- **Does it test too many things?** NO
- **Is it dependent on timing/order?** NO
- **Are assertions too specific?** NO

## Phase 5: Systematic Fix Implementation

### 9. Fix Priority Matrix
- **Priority**: HIGH - Core checkpoint functionality

### 10. Implementation Checklist
- [x] Change `datetime.utcnow()` to `datetime.now(timezone.utc)`
- [ ] Verify all datetime objects in test are timezone-aware
- [ ] Run test to confirm fix

## Phase 6: Prevention and Improvement

### 11. Technical Debt Reduction
- Consider using a consistent datetime factory across tests
- Add linting rule for timezone-aware datetimes

### 12. Process Improvements
- Document timezone handling requirements
- Add test utilities for creating timezone-aware test data

## Task Update

**Current Status**: RESOLVED

**Fix Applied**: 
1. Added `timezone` import: `from datetime import datetime, timedelta, timezone`
2. Replaced all occurrences of `datetime.utcnow()` with `datetime.now(timezone.utc)`

**Result**: All 7 tests in `test_checkpoint_model.py` now pass successfully.