# TASK-20250623-11: Interactive Agent CLI Sessions in Pipelines

## Problem
When a pipeline suspends for an interactive agent session, it currently just prints a message telling users to run `praxis pipeline resume <task_id>`. This creates poor UX as users need to:
1. Note the task ID
2. Exit the current command
3. Run a separate resume command
4. Have the conversation
5. Pipeline continues

## Goal
Enable interactive agent conversations directly within the same CLI session when a pipeline suspends.

## Technical Challenge
The pipeline executor runs in a ThreadPoolExecutor which doesn't have direct access to stdin. This causes issues:
- `Rich.Prompt.ask()` immediately raises EOFError
- `input()` also fails in the thread context
- The async execution model conflicts with synchronous terminal input

## Implementation Attempted
1. Modified `PipelineExecutor._execute_async` to catch `PipelineSuspendedException`
2. Added `_is_interactive_agent_suspension` to detect agent suspensions
3. Added `_handle_interactive_agent` to run the conversation loop
4. Successfully shows the interactive panel and session info
5. But input collection fails due to thread execution context

## Code Changes Made
- Modified `src/cli/pipeline.py` to handle agent suspensions inline
- Created plugin tool adapter for using plugins as agent tools
- Improved agent prompt injection for pipeline context
- Fixed file organization (renamed mcp_integration.py to pipeline_tools.py)

## Current Status
- ✅ Pipeline detects agent suspension correctly
- ✅ Interactive session UI displays properly  
- ❌ Input collection fails in ThreadPoolExecutor context
- ✅ Plugin tool adapter works for agent tools
- ✅ Agent can call resume_pipeline tool

## Possible Solutions
1. **Restructure CLI execution** - Don't use ThreadPoolExecutor for interactive pipelines
2. **Use asyncio natively** - Run pipeline directly in async context with proper stdin handling
3. **Separate interactive handler** - Fork a subprocess for interactive sessions
4. **Queue-based approach** - Use a message queue between threads for input/output

## Recommendation
The cleanest solution would be to detect if a pipeline has interactive steps upfront and run it in a different execution mode that preserves stdin access. This aligns with the architecture guide's vision of seamless agent interactions.