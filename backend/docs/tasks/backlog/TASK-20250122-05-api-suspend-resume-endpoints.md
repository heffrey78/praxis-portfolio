# TASK-20250122-05 - API Suspend/Resume Endpoints
Status: BACKLOG
Priority: MEDIUM
Assignee: TBD
Created: 2025-01-22
Updated: 2025-01-22

## User Story
As a web UI developer
I want REST and GraphQL endpoints for pipeline suspend/resume
So that I can build interactive web interfaces for suspended pipelines

## Acceptance Criteria
- [ ] Add REST endpoint GET /api/v1/tasks/{task_id}/checkpoint
- [ ] Add REST endpoint POST /api/v1/tasks/{task_id}/resume
- [ ] Add GraphQL query for checkpoint details
- [ ] Add GraphQL mutation for pipeline resume
- [ ] Support WebSocket notifications for suspension events
- [ ] Include suspend info and schema in responses
- [ ] Validate resume data against schema
- [ ] Handle concurrent resume attempts
- [ ] Create API documentation
- [ ] Add comprehensive tests

## Gherkin Scenarios
```gherkin
Feature: API Suspend/Resume Support

Scenario: Get checkpoint info via REST
  Given a suspended pipeline with checkpoint
  When I GET /api/v1/tasks/{task_id}/checkpoint
  Then I receive checkpoint details
  And suspend_info includes the message
  And resume_schema shows expected format
  And suspended_steps lists all suspended steps

Scenario: Resume pipeline via REST
  Given a suspended pipeline
  When I POST /api/v1/tasks/{task_id}/resume with valid data
  Then the pipeline resumes execution
  And I receive 202 Accepted response
  And the response includes resume tracking ID

Scenario: GraphQL checkpoint query
  Given a suspended pipeline
  When I query checkpoint details via GraphQL
  Then I receive complete checkpoint information
  And can access nested suspend data
  And schema is properly typed

Scenario: WebSocket suspension notification
  Given an active WebSocket connection for task
  When the pipeline suspends
  Then I receive a suspension event
  And the event includes checkpoint ID
  And suspend reason is provided
```

## Testing & Validation Steps

### Unit Tests
- [ ] REST endpoint routing and validation
- [ ] GraphQL resolver logic
- [ ] Schema validation for resume data
- [ ] WebSocket event publishing
- [ ] Concurrent resume handling
- [ ] Error response formatting

### Integration Tests
- [ ] Full API flow with real pipeline
- [ ] WebSocket connection and events
- [ ] GraphQL subscription for updates
- [ ] Multiple client scenarios
- [ ] Load testing for concurrent requests

### Manual Testing Checklist
- [ ] Test with Postman/curl
- [ ] Verify GraphQL playground
- [ ] Check WebSocket with wscat
- [ ] Test validation errors
- [ ] Verify API documentation
- [ ] Test CORS handling

## Behavioral Contract

### REST API Endpoints

#### GET /api/v1/tasks/{task_id}/checkpoint
```python
@router.get("/tasks/{task_id}/checkpoint")
async def get_checkpoint(
    task_id: str,
    checkpoint_id: Optional[str] = Query(None)
) -> CheckpointResponse:
    """Get checkpoint information for suspended task."""
    checkpoint = checkpoint_manager.load_checkpoint(task_id, checkpoint_id)
    if not checkpoint:
        raise HTTPException(404, "Checkpoint not found")
    
    return CheckpointResponse(
        checkpoint_id=checkpoint.checkpoint_id,
        task_id=checkpoint.task_id,
        created_at=checkpoint.created_at,
        expires_at=checkpoint.expires_at,
        suspended_steps=checkpoint.suspended_steps,
        suspend_info=checkpoint.suspend_info,
        resume_schemas=checkpoint.suspend_schemas,
        status=checkpoint.status
    )

class CheckpointResponse(BaseModel):
    checkpoint_id: str
    task_id: str
    created_at: datetime
    expires_at: datetime
    suspended_steps: List[str]
    suspend_info: Dict[str, Dict[str, Any]]
    resume_schemas: Dict[str, Dict[str, Any]]
    status: Literal["suspended", "resuming", "resumed"]
```

#### POST /api/v1/tasks/{task_id}/resume
```python
@router.post("/tasks/{task_id}/resume", status_code=202)
async def resume_pipeline(
    task_id: str,
    resume_request: ResumeRequest,
    background_tasks: BackgroundTasks
) -> ResumeResponse:
    """Resume a suspended pipeline."""
    # Load checkpoint
    checkpoint = checkpoint_manager.load_checkpoint(
        task_id, 
        resume_request.checkpoint_id
    )
    if not checkpoint:
        raise HTTPException(404, "Checkpoint not found")
    
    # Validate resume data
    for step_name, schema in checkpoint.suspend_schemas.items():
        if step_name in resume_request.resume_data:
            validate_against_schema(
                resume_request.resume_data[step_name],
                schema
            )
    
    # Start resume
    if not checkpoint_manager.start_resume(checkpoint.checkpoint_id):
        raise HTTPException(409, "Pipeline already resuming")
    
    # Queue background execution
    resume_id = str(uuid.uuid4())
    background_tasks.add_task(
        execute_resume,
        checkpoint,
        resume_request.resume_data,
        resume_id
    )
    
    return ResumeResponse(
        resume_id=resume_id,
        message="Pipeline resume initiated",
        tracking_url=f"/api/v1/tasks/{task_id}/status"
    )

class ResumeRequest(BaseModel):
    checkpoint_id: Optional[str] = None
    resume_data: Dict[str, Dict[str, Any]]

class ResumeResponse(BaseModel):
    resume_id: str
    message: str
    tracking_url: str
```

### GraphQL Schema

```graphql
type Query {
  taskCheckpoint(taskId: ID!, checkpointId: ID): Checkpoint
}

type Mutation {
  resumePipeline(
    taskId: ID!
    checkpointId: ID
    resumeData: JSON!
  ): ResumeResult!
}

type Subscription {
  taskEvents(taskId: ID!): TaskEvent!
}

type Checkpoint {
  id: ID!
  taskId: ID!
  createdAt: DateTime!
  expiresAt: DateTime!
  status: CheckpointStatus!
  suspendedSteps: [SuspendedStep!]!
}

type SuspendedStep {
  name: String!
  suspendInfo: JSON!
  resumeSchema: JSON
}

enum CheckpointStatus {
  SUSPENDED
  RESUMING
  RESUMED
  EXPIRED
}

type ResumeResult {
  resumeId: ID!
  message: String!
  trackingUrl: String!
}

type TaskEvent {
  type: TaskEventType!
  taskId: ID!
  timestamp: DateTime!
  data: JSON!
}

enum TaskEventType {
  SUSPENDED
  RESUMED
  COMPLETED
  FAILED
}
```

### WebSocket Events

```python
class TaskEventManager:
    """Manages WebSocket connections and events."""
    
    async def publish_suspension(
        self,
        task_id: str,
        checkpoint_id: str,
        suspend_info: Dict[str, Any]
    ):
        """Publish suspension event to connected clients."""
        event = {
            "type": "SUSPENDED",
            "taskId": task_id,
            "timestamp": datetime.utcnow().isoformat(),
            "data": {
                "checkpointId": checkpoint_id,
                "suspendInfo": suspend_info
            }
        }
        
        await self.broadcast_to_task_subscribers(task_id, event)

# WebSocket endpoint
@router.websocket("/ws/tasks/{task_id}")
async def task_websocket(websocket: WebSocket, task_id: str):
    await websocket.accept()
    await event_manager.subscribe_to_task(websocket, task_id)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await event_manager.unsubscribe_from_task(websocket, task_id)
```

## Parent/Sub Tasks
- Parent Task: TASK-20250121-17-dag-executor-suspend-resume
- Related: TASK-20250122-02-cli-resume-command
- Sub Tasks: None

## Cross-Task Validation
- Must integrate with CheckpointManager
- Must handle PipelineSuspendedException events
- Must validate against suspend schemas
- WebSocket events must fire on suspension
- Must prevent concurrent resume attempts

## Implementation Details

### File Changes
```
src/api/
├── pipeline.py (MODIFY - add checkpoint endpoints)
├── models.py (ADD - checkpoint response models)
└── websocket.py (ADD - WebSocket support)

src/graphql/
├── schema.py (MODIFY - add checkpoint types)
├── resolvers.py (ADD - checkpoint resolvers)
└── subscriptions.py (ADD - task event subscriptions)
```

### API Documentation
- OpenAPI/Swagger for REST endpoints
- GraphQL schema documentation
- WebSocket event documentation
- Example requests and responses
- Error code reference

### Security Considerations
- Authenticate checkpoint access
- Validate task ownership
- Rate limit resume attempts
- Sanitize suspend info display
- CORS configuration for web UI

## Notes
- Consider SSE as alternative to WebSocket
- May need long-polling fallback
- GraphQL subscriptions need proper setup
- Consider caching checkpoint data
- Future: Batch resume for multiple steps 